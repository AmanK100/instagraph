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

## Working with the graph

Select **one CSV** from the dataset picker. The filename can be anything; files in subfolders of `data/` are available individually. Use **Reload data** after recording more reels.

1. **Prepare the CSV.** Give every observation a unique numeric `Reel #`. In `Human summary`, separate labels with commas, for example `spotify, dark humor`. Rows containing only a reel number are skipped. Include a `Reel URL` to show an Instagram preview when the account permits embedding.
2. **Play or scrub.** Play reveals one reel at a time in numeric order. Drag the white slider to pause and move to a particular observation. An edge appears as soon as both reels are visible. Positions stay fixed during playback.
3. **Follow a topic.** Click its name in the legend to highlight matching reels and see how often it occurs among the last ten revealed reels. Click again to clear. A reel can appear under multiple topics. Its first recurring label determines its color and position. Gray reels have no recurring label.
4. **Inspect an observation.** Click a reel number to see its URL, caption, engagement counts, summaries, topic memberships, and any other populated CSV fields. Click an edge to see the shared labels and compare both descriptions.

### Topics, links, and positions

- Every comma-separated Human summary label is matched in full. Matching ignores capitalization, extra whitespace, repeated labels, and empty entries. A label appears in the legend once two reels use it.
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
