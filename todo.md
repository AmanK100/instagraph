# Instagraph research plan

## Dataset and controls

- [x] Put the title first. Choose a CSV from the dataset dropdown, including the active and passive scroll sessions. Show counts for reels, scored rows, unscored rows, groups, and links. Reload the selected file as more observations arrive.
- [x] Support partial rows and datasets containing only AI and human descriptions. Use Reel # as the encounter-order identifier within each dataset.
- [x] Arrange graph settings horizontally above the network. Give each of the 18 inputs an independent weight, including all ten comment columns. Apply weight edits together. Calculate group colors automatically.
- [x] Offer uniform node size and minimum or maximum observed engagement with linear or logarithmic scaling. Read Likes, Comments, Reposts, Shares, and Saves. Parse comma separators and K/M suffixes. Keep observed zeroes, ignore missing measures, and use a common size when an entire dataset has no counts.

## Network and reel inspection

- [x] Encode text locally with pinned multilingual MiniLM and reuse cached vectors for unchanged text. Keep captions independently adjustable and initially disabled. Calculate cosine distances, automatic Louvain groups, nearest-neighbor edges, and a t-SNE map. Save dataset and model revisions with the run settings.
- [x] Give the zoomable network a full-width, viewport-height section below the settings. Use a near-black star field, light edges, numbered reels, and a group legend.
- [x] Select a node to emphasize it, its directly connected neighbors, and their links. Open a scrollable inspector at the side. Show Reel #, then Reel URL, then the remaining fields in CSV order with a placeholder for missing values. Close the inspector to clear the highlight. Remove the caption research panel and review workflow.

## Future work

- [ ] **Tune the default weights.** Sample reels from both datasets, collect judgments of which neighbors share the subject, and compare candidate settings on held-out judgments. Check performance separately on description-only rows and rows with richer metadata. Save the winning weights as a versioned default and keep every weight editable.
- [ ] **Name the groups in a separate Python module.** Add `group_names.py` after clustering. For each group, select representative reels near its center and extract phrases common within the group and distinctive relative to the rest of the dataset. Propose a short name from those phrases, show the supporting reel numbers, and allow a mixed or uncertain result. Evaluate names on real groups. The embedding model supplies similarity scores; phrase extraction or a separate text-generation step supplies the words.
- [ ] **Evaluate reel video embeds.** Check Instagram's supported embedding options using eligible public reel URLs. Load a player on demand. Retain a usable link or missing-value placeholder when playback is unavailable.
- [ ] **Explore a scroll-path overlay.** Trace encounter order by ascending Reel # as an optional visual layer independent of topic distances, group colors, and layout.
