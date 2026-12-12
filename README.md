# Instagraph

Instagraph replays one Instagram feed in scroll order. Each node is a reel, and each edge connects two reels that share a label from the **Human summary** column. The black canvas, white reel numbers, and white playback slider keep topic colors visible as the network fills in.

## Run locally

Use Python 3.12. From the repository directory, run the following commands.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

Open [the local dashboard](http://127.0.0.1:8050). Use the dataset picker to switch between CSVs in `data/`. Refresh the page to discover newly added files. Use `--csv PATH` to choose a startup dataset or `--port NUMBER` to change the port.

## Extend the feed

1. Replace `data/reels_data - llama893 - Run template.csv` with the longer CSV. Keep the headers and the original reel numbers. Give each new observation a unique numeric `Reel #`. Rows containing only a reel number are skipped until you add an observation.
2. In `Human summary`, separate topic labels with commas, for example `spotify, dark humor`. Include a `Reel URL` for the Instagram preview where the account permits embedding.
3. Click **Reload data** in the running dashboard. This rereads the selected file, rebuilds its topics and links, and resets playback to the beginning. For a separate session, add a different CSV under `data/`, refresh the page, and select it from the dataset picker.

Keep the current file path and reel #70 when extending this session. Reel **#70** was the first dark-humor reel and the only reel the researcher liked and shared.

**Larger feeds.** A label shared by *n* reels connects all *n(n − 1)/2* pairs. For example, 100 reels with the same label produce 4,950 links. Common labels can therefore increase layout and browser rendering time quickly as you add observations.

## Classify reels

In [labels.md](labels.md), change `[ ]` to `[x]` for each Human summary label you classify as offensive. Save and choose **Reload data**. Add newly observed labels to the checklist using the same format. An unchecked or unlisted label alone places a reel on the left.

Any checked label places a reel on the right, including labels that occur only once. When several match, their order in the CSV determines the primary cluster. When checked in the label list, **dark humor** sits at the left edge of the offensive side, closest to the other reels. The **Offensive red / other gray** checkbox shows every offensive reel in the same dark red and all other reels in gray. Both views use the same positions and preserve every shared-label link.

## Working with the graph

1. **Play or scrub.** Play reveals one reel at a time in numeric order. Drag the white slider to pause and move to a particular observation. An edge appears as soon as both reels are visible. Each colored map region displays its topic name above the cluster when its first reel appears. Positions stay fixed during playback.
2. **Follow a topic.** Open a reel and choose **Topics** in the sidebar. Each recurring label shows its frequency across the feed and the other reels it connects to. Use **Highlight** to see that topic on the graph and its count among the last ten revealed reels. Click again to clear. A reel can appear under multiple topics. The first checked label takes priority over the first recurring label for map placement. In the topic palette, gray reels generally have no recurring label. When a gray reel has a Human summary, its own label appears above it as soon as the reel is revealed.
3. **Inspect an observation.** Click a reel number to open its full-height sidebar with a viewport-sized Instagram embed, its URL, caption, engagement counts, summaries, topic memberships, and any other populated CSV fields. Click an edge to see the shared labels and compare both descriptions.

### Topics, links, and positions

- Every comma-separated Human summary label is matched in full. Matching ignores capitalization, extra whitespace, repeated labels, and empty entries. A label forms a topic group once two reels use it.
- Every distinct pair of reels sharing any label gets one undirected edge. An edge lists all labels the pair shares, and its layout weight is their count. Each topic forms a fully connected group. Other CSV fields remain available in the inspector.
- ForceAtlas2 arranges the shared-label network. Topic regions are then spaced to accommodate the largest supported node sizes. Topics with overlapping membership can share related shades. Translucent edges blend their endpoint colors through a lighter topic-colored midpoint.
- Node size defaults to each reel’s largest recorded engagement count on a logarithmic scale. Zero or missing counts use the minimum diameter. Other sizing options are available in the dropdown.
- Run settings and CSV hashes are recorded under `.instagraph/runs/`.

The overlap calculation and force-directed layout are inspired by the [Twitch Atlas overlap code](https://github.com/KiranGershenfeld/VisualizingTwitchCommunities/blob/AutoAtlasGeneration/AtlasGeneration/Python/CalculateOverlaps.py) and its [Gephi rendering code](https://github.com/KiranGershenfeld/VisualizingTwitchCommunities/blob/AutoAtlasGeneration/AtlasGeneration/Java/App.java).

## Source files

| File | Responsibility |
| --- | --- |
| `reels.py` | Read and validate the CSV snapshot |
| `graph.py` | Build all shared-label links, topic colors, and map positions |
| `research.py` | Store research run settings |
| `app.py` | Serve the dashboard and handle interactions |
