# Instagraph

Explore the Instagram Reels CSV as a local similarity network. Click a reel number to highlight its connected neighbors and open its CSV record. Click a link for the exact cosine distance.

## Run locally

Use Python 3.12. From the repository directory, run the following commands.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

Open [the local dashboard](http://127.0.0.1:8050). The first run downloads the pinned multilingual MiniLM model. Text encoding and clustering run on your machine. Later runs reuse the downloaded model and cached field vectors. Use the dataset picker to switch between CSVs in `data/`. Refresh the page to discover newly added files. Use `--csv PATH` to choose a startup dataset or `--port NUMBER` to change the port.

## Working with the graph

Put each recording pair in its own folder, for example `data/set1/` and `data/set2/`. Each folder needs one CSV whose filename starts with `active` and one starting with `passive` (case-insensitive). Existing filenames such as `active01  - Run template.csv` work. Select **set1 · Active + Passive** in **Dataset or pair**. Files in incomplete or ambiguous folders remain available individually. A pair directly under `data/` also works. Refresh the page after adding a new set; use **Reload data** after editing the selected CSVs.

**Group by → CSV tag** is the default. Enter one primary category in each reel's `Tag` cell and choose **Reload data**. Capitalization and extra whitespace are ignored. Each tag gets its own cloud in both sessions; the enabled content fields position described reels inside it. For links between two described, tagged reels, distance is (cosine distance + 9 × tag mismatch) / 10. A tag alone is sufficient for membership. Gray untagged reels stay in the scroll sequence and are excluded from tag diversity. Choose **Automatic topics** to restore inferred groups and keyword labels.

Automatic field weights are recalculated from the selected CSV contents at startup and on **Reload data**. To compare sessions, choose **Active + Passive**, which fits one set of weights and one clustering to the pooled reels. The tuner measures how well each field reproduces the pairwise similarity rankings of an independent summary. It prefers human summaries when available, skips copies of the field text, and compares usernames and audio by exact match. It requires six distinct paired descriptions and variation in both similarity rankings. With sparse evidence it shrinks estimates toward the existing defaults. This measures agreement with summaries, a proxy for topic similarity. Session labels, scroll order and engagement counts are excluded from the objective. Switch to **Manual** under **Field weights** to edit the displayed values and apply them. Each run records the weights, tuning diagnostics and CSV hashes.

**Topic variety by session** compares the distribution of scored reels across the same topic groups. It shows coverage, the share in the largest group, and the effective number of groups (exponential Shannon entropy). Four equally frequent groups give a value of four; concentration in one group brings it closer to one. Open **Compare topic shares** for each group's count and percentage. Unscored observations are counted in coverage and omitted from the topic distribution. Results describe the loaded sessions and can change as missing fields are filled.

- Edit the CSV normally and choose **Reload CSV** to apply your edits with the last applied weights. **Apply settings** reads the current CSV and applies the 18 field weights together. Blank fields contribute zero. A reel needs at least one available, enabled semantic field to be scored.
- Colors show automatic topic groups. Louvain groups reels connected by recurring near-neighbor relationships. Each reel votes for its five nearest scored neighbors with decreasing weight by rank. Mutual choices add together. **Group resolution** controls how finely the algorithm divides the network. The default is 1. The CSV Tag is available for inspection.
- The t-SNE map uses the same cosine distances to show local neighborhoods in two dimensions. Changing resolution updates colors while preserving positions. Changing visible neighbors updates the displayed links while preserving both groups and positions.
- Links are the union of the nearest neighbors for each scored reel. A node can have more than the chosen number of links when other reels select it. Screen positions approximate these relationships. **Reel #** records scroll order and labels the nodes.
- Node size defaults to uniform. Choose the largest or smallest available engagement count for each reel and scale its diameter linearly or with `log1p`. Missing counts are skipped. A recorded zero counts toward the minimum. All-missing datasets retain uniform sizes.
- Caption weight starts at zero. Expand **Field weights** to change it or any other input before applying settings.
- Local state is under `.instagraph/`. It includes model files, reusable field vectors, and a JSON settings record for each run. Keep the matching CSV revision to reproduce a run.

## Source files

| File | Responsibility |
| --- | --- |
| `reels.py` | Read and validate the CSV snapshot |
| `embeddings.py` | Tokenize, cache field vectors, combine weighted text and identity features |
| `graph.py` | Find nearest neighbors, cluster scored reels, and calculate layout positions |
| `research.py` | Store research run settings |
| `app.py` | Serve the dashboard and handle interactions |
