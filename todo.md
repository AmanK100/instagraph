# Instagraph research plan

## Next priority

- [ ] **Finish the active and passive CSVs.** Start with the 40 active and 41 passive reels currently unscored. Add a summary for each, then fill the remaining observable fields in both sessions using the same collection criteria. Keep the original Reel # and leave unavailable values blank.
- [ ] Reload **Active + Passive** with automatic weights and check the scored count for each session. Record remaining gaps before interpreting the paths.
- [ ] **Check for a sustained run in one topic.** Read the two topic strips from scroll 1 onward and replay the paths together. Does active scrolling settle into one named group while passive scrolling keeps moving among groups? Record the group, the first and last reel numbers in its longest uninterrupted run, and the corresponding passive stretch. Treat an unscored reel as a gap. Report what the data show even if the two sessions look similar.

## Dataset and controls

- [x] Put the title first. Choose a CSV from the dataset dropdown, including the active and passive scroll sessions. Show counts for reels, scored rows, unscored rows, groups, and links. Reload the selected file as more observations arrive.
- [x] Support partial rows and datasets containing only AI and human descriptions. Use Reel # as the encounter-order identifier within each dataset.
- [x] Arrange graph settings horizontally above the network. Give each of the 18 inputs an independent weight, including all ten comment columns. Apply weight edits together. Calculate group colors automatically.
- [x] Offer uniform node size and minimum or maximum observed engagement with linear or logarithmic scaling. Read Likes, Comments, Reposts, Shares, and Saves. Parse comma separators and K/M suffixes. Keep observed zeroes, ignore missing measures, and use a common size when an entire dataset has no counts.

## Network and reel inspection

- [x] Encode text locally with pinned multilingual MiniLM and reuse cached vectors for unchanged text. Keep captions independently adjustable and initially disabled. Calculate cosine distances, automatic Louvain groups, nearest-neighbor edges, and a t-SNE map. Save dataset and model revisions with the run settings.
- [x] Give the zoomable network a full-width, viewport-height section below the settings. Use a near-black star field, group-colored links within clusters, faint bridges between clusters, numbered reels, and a group legend.
- [x] Select a node to emphasize it, its directly connected neighbors, and their links. Open a scrollable inspector at the side. Show Reel #, then Reel URL, then the remaining fields in CSV order with a placeholder for missing values. Close the inspector to clear the highlight. Remove the caption research panel and review workflow.

- [x] Describe groups with up to three keywords from enabled text. Show keyword labels in the legend and supporting reel IDs in the inspector. Distinguish shared keywords from details of representative reels.
- [x] Overlay active and passive scroll paths on the shared graph and animate them in encounter order. Compare topic strips, group shares, effective group counts, and scoring coverage.
- [x] Recalculate automatic field weights on CSV reload using agreement with independent summaries. Record weights and tuning diagnostics with each run.

## Future work

- [ ] **Simplify Render deployment.** Check in the build and start commands so the dashboard can launch from the repo without pasting inline Python. Prepare embeddings during the build, serve on `0.0.0.0:$PORT`, and verify that pushing an updated CSV to `main` refreshes the hosted graph.
- [ ] After data collection, validate automatic weights against held-out human judgments of which reels share a subject. Check description-only and metadata-rich rows separately.
- [ ] **Evaluate reel video embeds.** Check Instagram's supported embedding options using eligible public reel URLs. Load a player on demand. Retain a usable link or missing-value placeholder when playback is unavailable.
