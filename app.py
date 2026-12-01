"""Local Dash interface for exploring reel datasets."""
import argparse
import math
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

import dash_cytoscape as cyto
from dash import Dash, Input, Output, State, ctx, dcc, html, no_update

from embeddings import AI, DEFAULTS, text_vectors
from graph import build_graph, colors
from reels import METRICS, datasets, default_csv, load_reels, parse_count
from research import save_run

FIELDS = list(DEFAULTS)
SIZE_OPTIONS = {
    "uniform": "Uniform",
    "max": "Maximum · linear",
    "max-log": "Maximum · log",
    "min": "Minimum · linear",
    "min-log": "Minimum · log",
}


def snapshot(path, weights, k, resolution):
    rows, digest = load_reels(path)
    elements, neighbors, _ = build_graph(rows, text_vectors(rows), weights, k, resolution)
    run = save_run(path, digest, weights, k, resolution)
    counts = Counter(e["data"]["cluster"] for e in elements if "position" in e)
    palette = colors(counts)
    for element in elements:
        node = element["data"]
        node["run"] = run
        if "position" in element:
            node["color"] = palette[node["cluster"]]
    engagement = {}
    for rid, row in rows.items():
        observed = [parse_count(row.get(field)) for field in METRICS]
        values = [v for v in observed if v is not None]
        if values:
            engagement[rid] = {"min": min(values), "max": max(values)}
    return {"file": path.name, "rows": rows, "fields": list(next(iter(rows.values()), {})),
            "elements": elements, "counts": counts, "scored": len(neighbors), "engagement": engagement,
            "run": run, "weights": weights, "k": k, "resolution": resolution}


def sizes(data, mode):
    if mode == "uniform" or not data["engagement"]:
        return dict.fromkeys(data["rows"], 31)
    kind = mode.split("-")[0]
    values = {rid: ends[kind] for rid, ends in data["engagement"].items()}
    if mode.endswith("-log"):
        values = {rid: math.log1p(v) for rid, v in values.items()}
    top = max(values.values())
    return {rid: (18 + 39 * values[rid] / top if top else 18) if rid in values else 14
            for rid in data["rows"]}


def stylesheet(data, mode, focus):
    styles = [
        {"selector": "node", "style": {"label": "data(label)", "font-family": "Arial",
         "font-size": 12, "font-weight": "bold", "text-valign": "center", "text-halign": "center",
         "color": "#06070b", "background-color": "data(color)", "border-width": 1, "border-color": "#abb4ca"}},
        {"selector": "edge", "style": {"width": 1.5, "line-color": "#edf4ff", "opacity": 0.48,
                                       "curve-style": "straight"}},
        {"selector": 'node[cluster = "Unscored"]', "style": {"shape": "round-rectangle", "color": "#f2f4ff"}},
    ]
    adjacent, links = set(), set()
    selected = (focus or {}).get("id")
    if selected:
        for element in data["elements"]:
            e = element["data"]
            if selected in (e.get("source"), e.get("target")):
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
    return styles


def stats(data):
    total = len(data["rows"])
    counts = [(total, "Reels"), (data["scored"], "Scored"), (total - data["scored"], "Unscored"),
              (len(data["counts"]) - int("Unscored" in data["counts"]), "Groups"),
              (len(data["elements"]) - total, "Links")]
    return [html.Div([html.Strong(n), html.Span(label)]) for n, label in counts]


def inspector(rid, data):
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
    entries.extend((field, row.get(field, "")) for field in data["fields"] if field not in {"Reel #", "Reel URL"})
    return [html.H2(f"Reel #{rid}"), html.Dl([html.Div([html.Dt(field), html.Dd(value or "Not recorded",
            className="" if value else "missing")]) for field, value in entries])]


def number_field(label, field_id, value, **options):
    return html.Label([html.Span(label), dcc.Input(id=field_id, type="number", value=value, debounce=True,
                                                  **options)], className="field")


def picker(options, value, name):
    return dcc.Dropdown(id=name, options=options, value=value, clearable=False, searchable=False)


def controls():
    weights = [number_field("Meta AI summary" if f == AI else f, f"weight-{i}", DEFAULTS[f], min=0, step="any")
               for i, f in enumerate(FIELDS)]
    return html.Section([
        html.Div([html.H2("Graph settings"),
                  number_field("Group resolution", "resolution", 1, min=.1, max=5, step=.1),
                  number_field("Visible neighbors", "k", 5, min=1, step=1),
                  html.Div([html.Label("Node size", htmlFor="size"),
                            picker([{"label": v, "value": k} for k,v in SIZE_OPTIONS.items()], "uniform", "size")],
                           className="size-control"),
                  html.Button("Apply settings", id="apply", className="primary")], className="settings-row"),
        html.Details([html.Summary(["Field weights", html.Small("18 inputs")]),
                      html.Div(weights, className="weights")]),
        html.Div(id="error", role="alert")], className="controls", id="settings")


def create_app(path=None):
    starting = (path or default_csv()).resolve()
    app = Dash(__name__, title="Instagraph · Reel explorer", update_title=None)
    initial = snapshot(starting, DEFAULTS, 5, 1)

    def layout():
        options = [{"label": p.name, "value": str(p)} for p in datasets(starting)]
        return html.Main([
            dcc.Store(id="dataset", data=initial), dcc.Store(id="focus"),
            html.Div([html.Header([html.Div([html.I(className="orbit", **{"aria-hidden": "true"}),
                                              html.H1("Instagraph")], className="brand"),
                                   html.Span("Instagram Reels research")]),
                      html.Div([html.Div([html.Label("Dataset", htmlFor="file"),
                                          picker(options, str(starting), "file")], className="dataset-picker"),
                                html.Button("Reload CSV", id="reload"),
                                html.Div(stats(initial), id="stats", className="stats")], className="data-bar"),
                      controls()], className="setup"),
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
                  Input("file","value"), Input("apply","n_clicks"), Input("reload","n_clicks"),
                  State("dataset","data"), State("k","value"), State("resolution","value"),
                  *[State(f"weight-{i}","value") for i in range(len(FIELDS))], prevent_initial_call=True)
    def update(selected, _apply, _reload, previous, k, resolution, *values):
        try:
            available = {str(p): p for p in datasets(starting)}
            if selected not in available:
                raise ValueError("The selected CSV is unavailable.")
            if ctx.triggered_id == "apply":
                if any(v is None or not math.isfinite(v) or v < 0 for v in values):
                    raise ValueError("Enter a finite, nonnegative weight for every field.")
                if k is None or not math.isfinite(k) or k < 1 or k != int(k) or resolution is None or not .1 <= resolution <= 5:
                    raise ValueError("Use a positive whole neighbor count and a resolution between 0.1 and 5.")
                weights = dict(zip(FIELDS, values))
            else:
                weights, k, resolution = previous["weights"], previous["k"], previous["resolution"]
            data = snapshot(available[selected], weights, int(k), float(resolution))
        except (ValueError, OSError) as exc:
            return no_update, no_update, no_update, no_update, f"Could not load settings or dataset. {exc}"
        message = "" if data["scored"] else "No scored reels. Enable a text field with recorded data."
        return data, data["elements"], stats(data), data["file"], message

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

    @app.callback(Output("network","stylesheet"), Output("inspect","children"), Output("drawer","hidden"),
                  Output("legend","children"), Output("size-note","children"),
                  Input("dataset","data"), Input("size","value"), Input("focus","data"))
    def display(data, mode, focus):
        if (focus or {}).get("run") != data["run"]:
            focus = None
        content = []
        if focus and "source" in focus:
            content = [html.H2(f"#{focus['source']} and #{focus['target']}"),
                       html.P(f"Cosine distance · {focus['distance']:.6f}")]
        elif focus:
            content = inspector(focus["id"], data)
        palette = colors(data["counts"])
        legend = [html.Span([html.I(style={"backgroundColor": c}), label]) for label,c in palette.items()]
        note = "Scroll to zoom · Drag to pan · Select a reel"
        if mode != "uniform":
            note = ("Smallest nodes have no recorded counts." if data["engagement"]
                    else "No engagement counts recorded. Showing uniform nodes.")
        return stylesheet(data, mode, focus if focus and "source" not in focus else None), content, not bool(focus), legend, note
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--port", type=int, default=8050)
    args = parser.parse_args()
    create_app(args.csv).run(host="127.0.0.1", port=args.port, debug=False)
