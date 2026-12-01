# Instagram Reels research

- [ ] Keep collecting reels and filling in existing rows in [the research CSV](data/active01%20%20-%20Run%20template.csv). Use one row per reel and preserve its Reel # and Reel URL when updating it.
- [ ] Treat a blank engagement count as unknown. Enter 0 only when a count of zero was observed. For example, a blank Saves cell should still allow that reel to appear in a Likes chart.
- [ ] Keep the Meta AI summary, human summary, and community note separate. Preserve the order of Top comment 1 through Top comment 10 and allow any of those fields to be empty.
- [ ] Choose the first research question to visualize. One starting point is how likes, comments, reposts, shares, and saves vary across reels. Show how many reels have a recorded value for each metric.
- [ ] Set up the visualization to read the current CSV on each run so that new reels and newly filled cells appear when the chart is refreshed.
