"""Local Dash interface for exploring reel datasets."""
import argparse
import math
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

import dash_cytoscape as cyto
from dash import ClientsideFunction, Dash, Input, Output, State, ctx, dcc, html, no_update

from embeddings import AI, DEFAULTS, text_vectors
from graph import TAG_WEIGHT, build_graph, build_tag_graph, colors
from group_names import name_groups
from reels import METRICS, dataset_label, datasets, default_csv, load_reels, parse_count
from research import save_run
from tuning import tune_weights

FIELDS = list(DEFAULTS)
DEFAULT_NODE_DIAMETER = 44
MAX_NODE_DIAMETER = DEFAULT_NODE_DIAMETER * (57 / 18)
SIZE_OPTIONS = {
    "uniform": "Uniform",
    "max": "Maximum · linear",
    "max-log": "Maximum · log",
    "min": "Minimum · linear",
    "min-log": "Minimum · log",
}


SCROLLS = {"active": ("Active Scrolling", "#ff4747"), "passive": ("Passive Scrolling", "#458aff")}


def session(path):
    return next((kind for kind in SCROLLS if path.stem.casefold().startswith(kind)), None)


def snapshot(paths, weights, k, resolution, grouping="tag"):
    rows, sources, order = {}, {}, {}
    for path in paths:
        records, digest = load_reels(path)
        sources[dataset_label(path)] = digest
        kind = session(path)
        prefix = kind[0].upper() if kind else ""
        for index in sorted(records, key=int):
            rid = prefix + index
            rows[rid] = records[index]
            if kind:
                order.setdefault(kind, []).append(rid)
    engagement = {}
    for rid, row in rows.items():
        observed = [parse_count(row.get(field)) for field in METRICS]
        values = [v for v in observed if v is not None]
        if values:
            engagement[rid] = {"min": min(values), "max": max(values)}
    size_data = {"rows": rows, "engagement": engagement}
    modes = [sizes(size_data, mode) for mode in SIZE_OPTIONS]
    diameters = {rid: max(mode[rid] for mode in modes) for rid in rows}
    vectors = text_vectors(rows)
    tuning = None
    if weights is None:
        weights, tuning = tune_weights(rows, vectors)
    if grouping == "tag":
        elements, _, _ = build_tag_graph(rows, vectors, weights, k, diameters)
        names = {}
    else:
        elements, neighbors, fields = build_graph(rows, vectors, weights, k, resolution, diameters)
        names = name_groups(rows, elements, neighbors, fields)
    run = save_run(sources, weights, k, resolution, tuning, grouping)
    counts = Counter(e["data"]["cluster"] for e in elements if "position" in e)
    palette = colors(counts)
    clusters = {e["data"]["id"]: e["data"]["cluster"] for e in elements if "position" in e}
    for element in elements:
        edge = element["data"]
        if "source" in edge:
            group = clusters[edge["source"]]
            if group == clusters[edge["target"]]:
                edge["cloud_color"] = palette[group]
    similarity_links = len(elements) - len(rows)
    for kind, sequence in order.items():
        for source, target in zip(sequence, sequence[1:]):
            elements.append({"data": {"id": f"path-{source}-{target}", "source": source,
                                      "target": target, "scroll": kind, "step": int(target[1:])}, "classes": kind})
    for element in elements:
        node = element["data"]
        node["run"] = run
        if "position" in element:
            node["color"] = palette[node["cluster"]]
    return {"file": " + ".join(sources), "rows": rows, "similarity_links": similarity_links,
            "scroll_order": {kind: [int(rid[1:]) for rid in sequence] for kind, sequence in order.items()},
            "fields": list(dict.fromkeys(field for row in rows.values() for field in row)),
            "elements": elements, "counts": counts, "group_names": names, "grouping": grouping,
            "scored": sum(e["data"]["scored"] for e in elements if "position" in e), "engagement": engagement,
            "run": run, "weights": weights, "tuning": tuning, "k": k, "resolution": resolution}


def sizes(data, mode):
    if mode == "uniform" or not data["engagement"]:
        return dict.fromkeys(data["rows"], DEFAULT_NODE_DIAMETER)
    kind = mode.split("-")[0]
    values = {rid: ends[kind] for rid, ends in data["engagement"].items()}
    if mode.endswith("-log"):
        values = {rid: math.log1p(v) for rid, v in values.items()}
    top = max(values.values())
    diameter_range = MAX_NODE_DIAMETER - DEFAULT_NODE_DIAMETER
    return {rid: DEFAULT_NODE_DIAMETER + (diameter_range * values.get(rid, 0) / top if top else 0)
            for rid in data["rows"]}


def stylesheet(data, mode, focus, visible=()):
    styles = [
        {"selector": "node", "style": {"label": "data(label)", "font-family": "Arial",
         "font-size": 12, "font-weight": "bold", "text-valign": "center", "text-halign": "center",
         "color": "#06070b", "background-color": "data(color)", "border-width": 1, "border-color": "#abb4ca"}},
        {"selector": "edge", "style": {"width": 1.2, "line-color": "#98a9b9", "opacity": 0.22,
                                       "curve-style": "straight"}},
        {"selector": "edge[cloud_color]", "style": {"width": 2, "line-color": "data(cloud_color)", "opacity": 0.68}},
        {"selector": 'node[cluster = "Unscored"]', "style": {"shape": "round-rectangle", "color": "#f2f4ff"}},
    ]
    adjacent, links = set(), set()
    selected = (focus or {}).get("id")
    if selected:
        for element in data["elements"]:
            e = element["data"]
            if not e.get("scroll") and selected in (e.get("source"), e.get("target")):
                adjacent.update([e["source"], e["target"]])
                links.add(e["id"])
        styles.append({"selector": "edge", "style": {"opacity": 0.06}})
    for rid, diameter in sizes(data, mode).items():
        props = {"width": diameter, "height": diameter}
        if selected and rid != selected:
            props.update({"opacity": 1 if rid in adjacent else 0.22})
        if rid == selected or rid in adjacent:
            props.update({"border-color": "#ffffff", "border-width": 4 if rid == selected else 2})
        styles.append({"selector": f'node[id = "{rid}"]', "style": props})
    for edge_id in links:
        styles.append({"selector": f'edge[id = "{edge_id}"]', "style": {"opacity": 0.95, "width": 2.8}})
    for kind, (_, color) in SCROLLS.items():
        styles.append({"selector": f"edge.{kind}", "style": {
            "display": "none", "width": 3, "opacity": 1,
            "curve-style": "unbundled-bezier", "control-point-distances": 26,
            "line-style": "solid",
            "line-color": color, "target-arrow-color": color, "target-arrow-shape": "triangle",
            "z-index": 10}})
    return styles


def stats(data):
    total = len(data["rows"])
    tags = data["grouping"] == "tag"
    missing = "Untagged" if tags else "Unscored"
    counts = [(total, "Reels"), (data["scored"], "Tagged" if tags else "Scored"), (total - data["scored"], missing),
              (len(data["counts"]) - int(missing in data["counts"]), "Groups"),
              (data["similarity_links"], "Similarity links")]
    return [html.Div([html.Strong(n), html.Span(label)]) for n, label in counts]


def group_label(group, data):
    topic = data["group_names"].get(group)
    return f"{group} · {topic['label']}" if topic else group


def comparison(data):
    if not all(data["scroll_order"].get(s) for s in SCROLLS):
        return html.P("Select Active + Passive to compare both sessions in the same topic groups.")
    clusters = {e["data"]["id"]: e["data"]["cluster"] for e in data["elements"] if "position" in e}
    palette = colors(data["counts"])
    counts, summaries = {}, []
    tagged = data["grouping"] == "tag"
    valid = "tagged" if tagged else "scored"
    missing = "Untagged" if tagged else "Unscored"
    for kind, (label, _) in SCROLLS.items():
        order = data["scroll_order"][kind]
        count = Counter(clusters[kind[0].upper() + str(i)] for i in order)
        count.pop(missing, None)
        counts[kind] = count
        total = count.total()
        detail = f"No {valid} reels"
        if total:
            shares = [n / total for n in count.values()]
            effective = math.exp(-sum(p * math.log(p) for p in shares))
            detail = f"{effective:.2f} effective groups · largest group {max(shares):.0%}"
        summaries.append(html.P([html.Strong(label + " · "), f"{total}/{len(order)} {valid} · {detail}"]))
        cells = []
        for index in order:
            group = clusters[kind[0].upper() + str(index)]
            cells.append(html.Span(title=f"Scroll {index} · {group_label(group, data)}",
                                   style={"backgroundColor": palette[group]}))
        summaries.append(html.Div(cells, className="topic-strip", role="img",
                                  **{"aria-label": f"{label}, topic groups in scroll order"}))
    chart = []
    for group in palette:
        if group == missing:
            continue
        cells = []
        for count in counts.values():
            n, total = count[group], count.total()
            share = n / total if total else 0
            cells.append(html.Td([html.Div(style={"width": f"{100 * share}%", "height": "6px",
                                                  "background": palette[group]}),
                                  f"{n} ({share:.0%})" if total else "—"]))
        chart.append(html.Tr([html.Th(group_label(group, data), scope="row"), *cells]))
    return [*summaries, html.P(f"Each mark is one scroll, in encounter order. Gray marks are {missing.lower()}. "
                               f"Higher effective group counts indicate a more varied mix. Percentages use {valid} reels only."),
            html.Details([html.Summary("Compare topic shares"),
                          html.Table([html.Thead(html.Tr([html.Th("Topic group"), html.Th("Active"), html.Th("Passive")])),
                                      html.Tbody(chart)])])]


def tuning_status(data):
    if data["tuning"] is None:
        return "Manual field weights."
    metrics = data["tuning"]["fields"]
    learned = sum(v["agreement"] is not None for v in metrics.values())
    return f"Auto-tuned {learned} of {len(metrics)} fields against independent summaries. Other fields use defaults."


def inspector(rid, data, group):
    row = data["rows"][rid]
    raw = row.get("Reel URL", "").strip()
    url = raw
    if raw.startswith(("www.instagram.com/", "instagram.com/")):
        url = "https://" + raw
    try:
        parts = urlsplit(url)
        linkable = parts.scheme in {"http", "https"} and bool(parts.hostname)
    except ValueError:
        linkable = False
    url_display = html.A(raw, href=url, target="_blank", rel="noopener noreferrer") if linkable else raw
    entries = [("Reel URL", url_display)]
    entries.append(("Topic group", group_label(group, data)))
    topic = data["group_names"].get(group)
    if topic:
        for keyword in topic["keywords"]:
            evidence = ", ".join(keyword["examples"])
            entries.append((keyword["term"], f"{keyword['kind']} · {keyword['hits']} of {data['counts'][group]} reels · {evidence}"))
    entries.extend((field, row.get(field, "")) for field in data["fields"] if field not in {"Reel #", "Reel URL"})
    return [html.H2(f"Reel #{rid}"), html.Dl([html.Div([html.Dt(field), html.Dd(value or "Not recorded",
            className="" if value else "missing")]) for field, value in entries])]


def number_field(label, field_id, value, **options):
    return html.Label([html.Span(label), dcc.Input(id=field_id, type="number", value=value, debounce=True,
                                                  **options)], className="field")


def picker(options, value, name):
    return dcc.Dropdown(id=name, options=options, value=value, clearable=False, searchable=False)


def controls(initial):
    weights = [number_field("Meta AI summary" if f == AI else f, f"weight-{i}", initial["weights"][f], min=0, step="any", disabled=True)
               for i, f in enumerate(FIELDS)]
    return html.Section([
        html.Div([html.H2("Graph settings"),
                  html.Div([html.Label("Group by", htmlFor="grouping"),
                            picker([{"label": "CSV tag", "value": "tag"},
                                    {"label": "Automatic topics", "value": "auto"}], "tag", "grouping")],
                           className="size-control"),
                  number_field("Group resolution", "resolution", 1, min=.1, max=5, step=.1, disabled=True),
                  number_field("Visible neighbors", "k", 5, min=1, step=1),
                  html.Div([html.Label("Node size", htmlFor="size"),
                            picker([{"label": v, "value": k} for k,v in SIZE_OPTIONS.items()], "uniform", "size")],
                           className="size-control"),
                  html.Button("Apply settings", id="apply", className="primary")], className="settings-row"),
        html.Details([html.Summary(["Field weights", html.Small("18 inputs")]),
                      dcc.RadioItems(id="weight-mode", options=[{"label": "Automatic", "value": "auto"},
                          {"label": "Manual", "value": "manual"}], value="auto", inline=True),
                      html.P(tuning_status(initial), id="tuning-status"),
                      html.Div(weights, className="weights")]),
        html.Details([html.Summary("How group names are chosen"), html.P(
            f"CSV tag mode uses your Tag column for cloud names and weights exact tag matches {TAG_WEIGHT}:1 "
            "against content for links between tagged reels. Fill Tag and reload to see those clouds. "
            "Automatic topics use group resolution and get up to three keywords from their reels. Enabled summaries come first, "
            "then other enabled text if summaries are missing. A shared keyword occurs in at least "
            "two distinct descriptions and is more common in this group. When shared keywords are "
            "scarce, representative details come from the third of reels closest to the group by "
            "average cosine distance. Select a reel to see the counts and examples for each keyword.")]),
        html.Div("" if initial["scored"] else "Fill the CSV Tag column and reload to see tag clouds.",
                 id="error", role="alert")], className="controls", id="settings")


def create_app(path=None):
    starting = (path or default_csv()).resolve()
    def choices():
        files = datasets(path)
        folders = {}
        for p in files:
            kind = session(p)
            if kind:
                folders.setdefault(p.parent, {}).setdefault(kind, []).append(p)
        result = {}
        for folder, sessions in sorted(folders.items()):
            if all(len(sessions.get(kind, [])) == 1 for kind in SCROLLS):
                result[f"pair:{folder}"] = [sessions[kind][0] for kind in SCROLLS]
        result.update({str(p): [p] for p in files})
        return result

    available = choices()
    initial_choice = next(iter(available)) if path is None else str(starting)
    app = Dash(__name__, title="Instagraph · Reel explorer", update_title=None)
    initial = snapshot(available[initial_choice], None, 5, 1)

    def layout():
        options = []
        for key, paths in choices().items():
            label = dataset_label(paths[0])
            if len(paths) == 2:
                folder = Path(label).parent
                label = f"{folder} · Active + Passive" if folder != Path(".") else "Active + Passive"
            options.append({"label": label, "value": key})
        return html.Main([
            dcc.Store(id="dataset", data=initial), dcc.Store(id="focus"),
            dcc.Store(id="base-style"), dcc.Interval(id="clock", interval=450, disabled=True),
            html.Div([html.Header([html.H1("Instagraph"),
                                   html.Span("Instagram Reels research")]),
                      html.Div([html.Div([html.Label("Dataset or pair", htmlFor="file"),
                                          picker(options, initial_choice, "file")], className="dataset-picker"),
                                html.Button("Reload data", id="reload"),
                                html.Div(stats(initial), id="stats", className="stats")], className="data-bar"),
                      controls(initial),
                      html.Section([html.H2("Topic variety by session"),
                                    html.Div(comparison(initial), id="comparison")], className="comparison"),
                      dcc.Checklist(id="paths", options=[
                          {"label": html.Span(label, style={"color": color, "marginRight": "1em"}), "value": kind}
                          for kind, (label, color) in SCROLLS.items()], value=[], inline=True),
                      html.Div([html.Button("Play", id="play", disabled=True),
                                html.Div(dcc.Slider(id="step", min=1, max=1, value=1, step=1,
                                                    marks=None, disabled=True, updatemode="drag"),
                                         style={"flex": "1", "minWidth": 0}),
                                html.Span(id="step-label", style={"fontVariantNumeric": "tabular-nums"})],
                               style={"display": "flex", "alignItems": "center", "gap": "1rem"})], className="setup"),
            html.Section([
                html.Div([html.H2("Similarity network"), html.Span(id="current-file", children=initial["file"]),
                          html.A("Graph settings", href="#settings")],
                         className="network-heading"),
                cyto.Cytoscape(id="network", elements=initial["elements"], stylesheet=stylesheet(initial,"uniform",None),
                               layout={"name": "preset", "fit": True, "padding": 36}, minZoom=.08, maxZoom=10,
                               responsive=True, style={"width": "100%", "height": "100%"}),
                html.Div([html.Div(id="legend", className="legend"), html.Small(id="size-note")], className="map-key"),
                html.Aside([html.Button("Close", id="close", className="close"),
                            html.Div(id="inspect")], id="drawer", hidden=True, **{"aria-label":"Reel inspector"}),
            ], className="map"),
        ])
    app.layout = layout

    @app.callback(Output("dataset","data"), Output("network","elements"), Output("stats","children"),
                  Output("current-file","children"), Output("error","children"),
                  Output("comparison","children"), Output("tuning-status","children"),
                  *[Output(f"weight-{i}", "value") for i in range(len(FIELDS))],
                  Input("file","value"), Input("apply","n_clicks"), Input("reload","n_clicks"), Input("weight-mode","value"),
                  Input("grouping","value"),
                  State("dataset","data"), State("k","value"), State("resolution","value"),
                  *[State(f"weight-{i}","value") for i in range(len(FIELDS))], prevent_initial_call=True)
    def update(selected, _apply, _reload, mode, grouping, previous, k, resolution, *values):
        try:
            available = choices()
            if selected not in available:
                raise ValueError("The selected CSV is unavailable.")
            if ctx.triggered_id == "apply":
                if mode == "manual" and any(v is None or not math.isfinite(v) or v < 0 for v in values):
                    raise ValueError("Enter a finite, nonnegative weight for every field.")
                if k is None or not math.isfinite(k) or k < 1 or k != int(k) or resolution is None or not .1 <= resolution <= 5:
                    raise ValueError("Use a positive whole neighbor count and a resolution between 0.1 and 5.")
                weights = dict(zip(FIELDS, values))
            else:
                weights, k, resolution = previous["weights"], previous["k"], previous["resolution"]
            data = snapshot(available[selected], None if mode == "auto" else weights, int(k), float(resolution), grouping)
        except (ValueError, OSError) as exc:
            return (no_update,) * 4 + (f"Could not load settings or dataset. {exc}",) + (no_update,) * (2 + len(FIELDS))
        message = "" if data["scored"] else ("Fill the CSV Tag column and reload to see tag clouds." if grouping == "tag"
                                             else "No scored reels. Enable a text field with recorded data.")
        return (data, data["elements"], stats(data), data["file"], message, comparison(data), tuning_status(data),
                *[data["weights"][f] for f in FIELDS])

    @app.callback(*[Output(f"weight-{i}", "disabled") for i in range(len(FIELDS))], Input("weight-mode", "value"))
    def lock_weights(mode):
        return [mode == "auto"] * len(FIELDS)

    @app.callback(Output("resolution", "disabled"), Input("grouping", "value"))
    def lock_resolution(grouping):
        return grouping == "tag"

    @app.callback(Output("focus","data"), Input("network","tapNode"), Input("network","tapEdge"),
                  Input("close","n_clicks"), Input("dataset","data"), prevent_initial_call=True)
    def select(node, edge, _close, data):
        prop = next(iter(ctx.triggered_prop_ids), "")
        if prop in {"network.tapNode", "network.tapEdge"}:
            item = (node if prop == "network.tapNode" else edge) or {}
            selected = item.get("data", {})
            if selected.get("run") == data["run"]:
                return selected
        return None

    app.clientside_callback(
        ClientsideFunction(namespace="scrolls", function_name="playback"),
        Output("step", "value"), Output("step", "max"), Output("step", "disabled"),
        Output("clock", "disabled"), Output("play", "children"), Output("play", "disabled"),
        Output("step-label", "children"),
        Input("paths", "value"), Input("dataset", "data"), Input("play", "n_clicks"),
        Input("clock", "n_intervals"), Input("step", "value"), State("clock", "disabled"))

    app.clientside_callback(
        ClientsideFunction(namespace="scrolls", function_name="draw"),
        Output("network", "stylesheet"), Input("base-style", "data"), Input("paths", "value"),
        Input("step", "value"), State("dataset", "data"))

    @app.callback(Output("base-style","data"), Output("inspect","children"), Output("drawer","hidden"),
                  Output("legend","children"), Output("size-note","children"),
                  Input("dataset","data"), Input("size","value"), Input("focus","data"), Input("paths","value"))
    def display(data, mode, focus, visible):
        if (focus or {}).get("run") != data["run"]:
            focus = None
        content = []
        if focus and focus.get("scroll"):
            if focus["scroll"] in visible:
                content = [html.H2(SCROLLS[focus["scroll"]][0]),
                           html.P(f"{focus['source']} → {focus['target']}")]
            else:
                focus = None
        elif focus and "source" in focus:
            content = [html.H2(f"#{focus['source']} and #{focus['target']}"),
                       html.P(f"{'Tag-mode distance' if data['grouping'] == 'tag' else 'Cosine distance'} · {focus['distance']:.6f}")]
        elif focus:
            content = inspector(focus["id"], data, focus["cluster"])
        palette = colors(data["counts"])
        legend = [html.Span([html.I(style={"backgroundColor": c}), group_label(label, data)])
                  for label, c in palette.items()]
        note = "Scroll to zoom · Drag to pan · Select a reel"
        if mode != "uniform":
            note = ("Zero or missing counts use the default node size." if data["engagement"]
                    else "No engagement counts recorded. Showing uniform nodes.")
        return stylesheet(data, mode, focus if focus and "source" not in focus else None, visible), content, not bool(focus), legend, note
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--port", type=int, default=8050)
    args = parser.parse_args()
    create_app(args.csv).run(host="127.0.0.1", port=args.port, debug=False)
