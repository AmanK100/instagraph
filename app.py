"""Local Dash interface for exploring reel datasets."""
import argparse
import math
import re
from pathlib import Path
from urllib.parse import urlsplit

import dash_cytoscape as cyto
from dash import ALL, ClientsideFunction, Dash, Input, Output, State, ctx, dcc, html, no_update

from graph import build_graph
from reels import AI, METRICS, dataset_label, datasets, default_csv, human_labels, load_reels, offensive_labels, parse_count
from research import save_run

PAGE_TITLE = "Instagram Reels Graph Visualization"
# This is a reported interaction in this observation session, independent of public engagement counts.
SESSION_FILE = "reels_data - llama893 - Run template.csv"
ENGAGED_REEL = "70"
DEFAULT_SIZE_MODE = "max-log"
DEFAULT_NODE_DIAMETER = 44
MAX_NODE_DIAMETER = DEFAULT_NODE_DIAMETER * (57 / 18)
SIZE_OPTIONS = {
    "uniform": "Uniform",
    "max": "Maximum · linear",
    "max-log": "Popularity · max engagement (log)",
    "min": "Minimum · linear",
    "min-log": "Minimum · log",
}


def snapshot(path):
    records, digest = load_reels(path)
    order = sorted(records, key=int)
    rows = {rid: records[rid] for rid in order}
    filename = dataset_label(path)
    sources = {filename: digest}
    steps = {rid: i for i, rid in enumerate(order, 1)}
    engagement = {}
    for rid, row in rows.items():
        observed = [parse_count(row.get(field)) for field in METRICS]
        values = [v for v in observed if v is not None]
        if values:
            engagement[rid] = {"min": min(values), "max": max(values)}
    size_data = {"rows": rows, "engagement": engagement}
    modes = [sizes(size_data, mode) for mode in SIZE_OPTIONS]
    diameters = {rid: max(mode[rid] for mode in modes) for rid in rows}
    offensive = offensive_labels()
    elements, topics, counts, palette, classes = build_graph(rows, diameters, offensive)
    run = save_run(sources, offensive)
    for element in elements:
        item = element["data"]
        item["run"] = run
        item["step"] = (steps[item.get("first_reel", item["id"])] if "position" in element else
                        max(steps[item["source"]], steps[item["target"]]))
    return {"file": filename, "rows": rows, "similarity_links": sum("source" in e["data"] for e in elements),
            "order": order, "topics": topics, "topic_classes": classes, "palette": palette,
            "elements": elements, "counts": counts, "engagement": engagement,
            "offensive_labels": sorted(offensive),
            "offensive_by_id": {e["data"]["id"]: e["data"]["offensive"]
                                for e in elements if "offensive" in e["data"]},
            "run": run}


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


def stylesheet(data, mode, focus):
    styles = [
        {"selector": "node", "style": {"label": "data(label)", "font-family": "Arial",
         "font-size": 12, "font-weight": "bold", "text-valign": "center", "text-halign": "center",
         "color": "#fff", "text-outline-color": "#000", "text-outline-width": 3,
         "background-color": "data(color)", "border-width": 1, "border-color": "#fff"}},
        {"selector": "edge", "style": {"width": 5, "opacity": .38, "line-fill": "linear-gradient",
                                       "line-gradient-stop-colors": "data(gradient)",
                                       "line-gradient-stop-positions": "0% 50% 100%",
                                       "curve-style": "straight"}},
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
        props = {"width": diameter, "height": diameter, "font-size": max(16, diameter * .38)}
        if data["file"] == SESSION_FILE and rid == ENGAGED_REEL:
            props.update({"border-style": "double", "border-width": 8})
        if selected and rid != selected:
            props.update({"opacity": 1 if rid in adjacent else 0.22})
        if rid == selected or rid in adjacent:
            props.update({"border-color": "#ffffff", "border-width": 4 if rid == selected else 2})
        styles.append({"selector": f'node[id = "{rid}"]', "style": props})
    for edge_id in links:
        styles.append({"selector": f'edge[id = "{edge_id}"]', "style": {"opacity": .85, "width": 8}})
    group = (focus or {}).get("group")
    if group:
        topic_class = data["topic_classes"][group]
        color = data["palette"][group]
        styles.extend([
            {"selector": "node", "style": {"opacity": .15}},
            {"selector": f"node.{topic_class}", "style": {"opacity": 1, "border-color": color, "border-width": 4,
                "underlay-color": color, "underlay-padding": 7, "underlay-opacity": .25}},
            {"selector": "edge", "style": {"opacity": .035}},
            {"selector": f"edge.{topic_class}", "style": {"opacity": .85, "width": 8}},
        ])
    styles.append({"selector": "node.map-title", "style": {
        "width": 1, "height": 1, "background-opacity": 0, "border-width": 0, "underlay-opacity": 0,
        "color": "data(color)", "font-size": "data(font_size)", "text-wrap": "wrap",
        "text-max-width": 1500, "text-outline-width": 5, "events": "no", "text-events": "no",
        "z-index": 10}})
    return styles


def stats(data):
    total = len(data["rows"])
    counts = [(total, "Reels"), (len(data["counts"]), "Recurring topics"),
              (data["similarity_links"], "Topic links")]
    if data["offensive_labels"]:
        counts.append((sum(data["offensive_by_id"].values()), "Offensive reels"))
    return [html.Div([html.Strong(n), html.Span(label)]) for n, label in counts]


def memberships(rid, data, primary_topic):
    total = len(data["order"])
    cards = []
    flagged = [label for label in human_labels(data["rows"][rid].get("Human summary", ""))
               if label in data["offensive_labels"]]
    if flagged:
        cards.append(html.P("Marked offensive · " + ", ".join(flagged)))
    for topic in data["topics"][rid]:
        others = [other for other in data["order"] if other != rid and topic in data["topics"][other]]
        count = len(others) + 1
        cards.append(html.Div([
            html.Div([html.Span(topic, className="topic-name"),
                      html.Button("Highlight", id={"type": "group-button", "group": topic},
                                  title=f"Highlight {topic} on the graph", n_clicks=0,
                                  **{"aria-label": f"Highlight {topic}", "aria-pressed": "false"})],
                     className="topic-heading"),
            html.P(f"{'Map color · ' if topic == primary_topic else ''}{count} of {total} reels"),
            html.Details([html.Summary(f"Connected reels ({len(others)})"),
                          html.P(", ".join(f"#{other}" for other in others))])
        ], className="topic-card", style={"--group-color": data["palette"][topic]}))
    singletons = [label for label in human_labels(data["rows"][rid].get("Human summary", ""))
                  if label not in data["counts"]]
    if singletons:
        cards.append(html.P("Only on this reel · " + ", ".join(singletons)))
    if not cards:
        cards.append(html.P("No topic labels recorded for this reel."))
    return html.Section([html.H3("Topic memberships"), *cards], id="memberships", tabIndex=-1)


def inspector(rid, data, primary_topic):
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
    details = []
    if linkable and parts.hostname.lower() in {"instagram.com", "www.instagram.com"}:
        match = re.fullmatch(r"/(reel|p)/([a-zA-Z0-9_-]+)/?", parts.path)
        if match:
            embed_url = f"https://www.instagram.com/{match[1]}/{match[2]}/embed/"
            details.append(html.Iframe(src=embed_url, title=f"Instagram reel {rid}",
                                       className="reel-player", allow="fullscreen"))
    preferred = ("Reel URL", "Caption", "Likes", "Comments", "Shares", AI, "Human summary")
    fields = dict.fromkeys((*preferred, *row))
    entries = [(field, url_display if field == "Reel URL" else row[field])
               for field in fields if field != "Reel #" and row.get(field, "").strip()]
    details.append(html.Dl([html.Div([html.Dt(field), html.Dd(value)]) for field, value in entries]))
    details.append(memberships(rid, data, primary_topic))
    return details


def picker(options, value, name):
    return dcc.Dropdown(id=name, options=options, value=value, clearable=False, searchable=False)


def controls():
    return html.Section([
        html.Div([html.H2("Graph settings"),
                  html.Div([html.Label("Node size", htmlFor="size"),
                            picker([{"label": v, "value": k} for k, v in SIZE_OPTIONS.items()],
                                   DEFAULT_SIZE_MODE, "size")], className="size-control")],
                 className="settings-row"),
        html.P("Every pair of reels sharing a Human summary label has a link. "
               "Check offensive labels in labels.md and reload data. Matching reels appear on the right."),
        html.Div(id="error", role="alert")], className="controls", id="settings")


def create_app(path=None):
    starting = (path or default_csv()).resolve()
    def choices():
        return {str(p): p for p in datasets(path)}

    initial_choice = str(starting)
    app = Dash(__name__, title=PAGE_TITLE, update_title=None)
    initial = snapshot(starting)

    def layout():
        options = [{"label": dataset_label(p), "value": key} for key, p in choices().items()]
        return html.Main([
            dcc.Store(id="dataset", data=initial), dcc.Store(id="focus"), dcc.Store(id="topic-focus"),
            dcc.Store(id="base-style"), dcc.Interval(id="clock", interval=450, disabled=True),
            html.Div([html.Header(html.H1(PAGE_TITLE)),
                      html.Div([html.Div([html.Label("Dataset", htmlFor="file"),
                                          picker(options, initial_choice, "file")], className="dataset-picker"),
                                html.Button("Reload data", id="reload"),
                                html.Div(stats(initial), id="stats", className="stats")], className="data-bar"),
                      controls()], className="setup"),
            html.Section([
                html.H2("Reel playback"),
                html.Button("Play", id="play", disabled=True),
                html.Div(dcc.Slider(id="step", min=0, max=max(1, len(initial["order"])), value=0, step=1,
                                    marks={}, disabled=True, updatemode="drag"), className="playback-slider"),
                html.Span(id="step-label"), html.Span(id="topic-window"),
                html.Button("Clear highlight", id="clear-topic", hidden=True),
            ], className="playback-toolbar"),
            html.Section([
                html.Div([html.H2("Shared topics"), html.Span(id="current-file", children=initial["file"]),
                          dcc.Checklist(id="classification", options=[{"label": "Offensive red / other gray",
                                        "value": "contrast"}], value=[], className="classification"),
                          html.A("Graph settings", href="#settings")],
                         className="network-heading"),
                cyto.Cytoscape(id="network", elements=initial["elements"], stylesheet=stylesheet(initial, DEFAULT_SIZE_MODE, None) + [{"selector": "[step]", "style": {"visibility": "hidden"}}],
                               autoungrabify=True, layout={"name": "preset", "fit": True, "padding": 36}, minZoom=.08, maxZoom=10,
                               responsive=True, style={"width": "100%", "height": "100%"}),
                html.Div([html.Strong(id="recent-count"), html.Div(id="recent-reels")],
                         id="recent-offensive", hidden=True),
            ], className="map"),
            html.Aside([html.Div([html.H2(id="drawer-title"),
                                  html.A("Topics", id="jump-topics", href="#memberships"),
                                  html.Button("Close", id="close")], className="drawer-heading"),
                        html.Div(id="inspect")], id="drawer", hidden=True,
                       **{"aria-labelledby": "drawer-title"}),
        ])
    app.layout = layout

    @app.callback(Output("dataset","data"), Output("network","elements"), Output("stats","children"),
                  Output("current-file","children"), Output("error","children"),
                  Input("file","value"), Input("reload","n_clicks"), prevent_initial_call=True)
    def update(selected, _reload):
        try:
            available = choices()
            if selected not in available:
                raise ValueError("The selected CSV is unavailable.")
            data = snapshot(available[selected])
        except (ValueError, OSError) as exc:
            return (no_update,) * 4 + (f"Could not load dataset. {exc}",)
        message = "" if data["counts"] else "No topic label appears on two reels yet."
        return data, data["elements"], stats(data), data["file"], message

    group_buttons_id = {"type": "group-button", "group": ALL}

    @app.callback(Output("focus","data"), Input("network","tapNode"), Input("network","tapEdge"),
                  Input("close","n_clicks"), Input("dataset","data"), prevent_initial_call=True)
    def select(node, edge, _close, data):
        prop = next(iter(ctx.triggered_prop_ids), "")
        if prop in {"network.tapNode", "network.tapEdge"}:
            item = (node if prop == "network.tapNode" else edge) or {}
            selected = item.get("data", {})
            if "first_reel" in selected:
                return no_update
            if selected.get("run") == data["run"]:
                return selected
        return None

    @app.callback(Output("topic-focus", "data"), Input("focus", "data"), Input(group_buttons_id, "n_clicks"),
                  Input("clear-topic", "n_clicks"), Input("dataset", "data"), State("topic-focus", "data"), prevent_initial_call=True)
    def select_topic(focus, clicks, _clear, data, previous):
        trigger = ctx.triggered_id
        if trigger in ("clear-topic", "dataset") or (trigger == "focus" and focus):
            return None
        # Closing the drawer also removes its dynamic buttons; preserve the map selection.
        if not isinstance(trigger, dict) or not focus or not any(clicks):
            return no_update
        topic = ctx.triggered_id["group"]
        if topic not in focus.get("topics", []) or "source" in focus:
            return no_update
        if previous and previous.get("group") == topic and previous.get("id") == focus["id"]:
            return None
        return {"run": focus["run"], "id": focus["id"], "group": topic}

    app.clientside_callback(
        ClientsideFunction(namespace="scrolls", function_name="playback"),
        Output("step", "value"), Output("step", "max"), Output("step", "disabled"),
        Output("clock", "disabled"), Output("play", "children"), Output("play", "disabled"),
        Output("step-label", "children"),
        Input("dataset", "data"), Input("play", "n_clicks"),
        Input("clock", "n_intervals"), Input("step", "value"), State("clock", "disabled"))

    app.clientside_callback(
        ClientsideFunction(namespace="scrolls", function_name="draw"),
        Output("network", "stylesheet"), Input("base-style", "data"),
        Input("step", "value"), Input("classification", "value"), State("dataset", "data"))

    app.clientside_callback(
        ClientsideFunction(namespace="scrolls", function_name="recentReels"),
        Output("recent-count", "children"), Output("recent-reels", "children"),
        Output("recent-offensive", "hidden"),
        Input("step", "value"), Input("dataset", "data"))

    app.clientside_callback(
        ClientsideFunction(namespace="scrolls", function_name="topicWindow"),
        Output("topic-window", "children"), Output("clear-topic", "hidden"), Input("step", "value"), Input("topic-focus", "data"),
        Input("dataset", "data"))

    @app.callback(Output("base-style", "data"), Output(group_buttons_id, "aria-pressed"),
                  Input("dataset", "data"), Input("size", "value"), Input("focus", "data"),
                  Input("topic-focus", "data"), Input(group_buttons_id, "id"))
    def highlight(data, mode, focus, topic, buttons):
        focus = focus or {}
        if focus.get("run") != data["run"] or "source" in focus:
            focus = {}
        group = None
        if topic and topic["run"] == data["run"] and (not focus or topic["id"] == focus.get("id")):
            group = topic["group"]
        pressed = ["true" if b["group"] == group else "false" for b in buttons]
        return stylesheet(data, mode, {"group": group} if group else focus), pressed

    @app.callback(Output("inspect","children"), Output("drawer","hidden"),
                  Output("drawer-title","children"), Output("jump-topics","hidden"),
                  Input("dataset","data"), Input("focus","data"))
    def display(data, focus):
        if (focus or {}).get("run") != data["run"]:
            return [], True, "", True
        content = []
        if focus and "source" in focus:
            title = f"#{focus['source']} and #{focus['target']}"
            content = [html.P("Shared labels · " + ", ".join(focus["topics"]))]
            panels = []
            for rid in (focus["source"], focus["target"]):
                row = data["rows"][rid]
                entries = [html.Div([html.Dt(field), html.Dd(row[field])])
                           for field in (AI, "Caption", "Human summary") if row.get(field, "").strip()]
                panels.append(html.Section([html.H3(f"Reel #{rid}"), html.Dl(entries)]))
            content.append(html.Div(panels, className="edge-comparison"))
        else:
            title = f"Reel #{focus['id']}"
            content = inspector(focus["id"], data, focus["primary_topic"])
        return html.Div(content, className="drawer-body", key=focus["id"]), False, title, "source" in focus
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--port", type=int, default=8050)
    args = parser.parse_args()
    create_app(args.csv).run(host="127.0.0.1", port=args.port, debug=False)
