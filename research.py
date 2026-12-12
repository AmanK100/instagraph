"""Local research records and reproducible run settings."""
import json
from datetime import datetime, timezone
from uuid import uuid4

from graph import SEED, CLUSTER_GAP, COLOR_FAMILY_MIN_SIMILARITY
from reels import STATE

def save_run(sources, offensive):
    name = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
    runs = STATE / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    settings = {"sources": sources, "groups": "comma-separated-human-labels",
                "edges": "all-pairs-with-any-shared-label", "edge_weight": "shared-label-count",
                "offensive_labels": sorted(offensive), "primary_topic": "first-checked-then-first-recurring", "layout": "forceatlas2-separated-topic-regions",
                "layout_seed": SEED, "cluster_gap": CLUSTER_GAP,
                "color_family_min_jaccard": COLOR_FAMILY_MIN_SIMILARITY}
    if len(sources) == 1:
        settings["csv"], settings["csv_sha256"] = next(iter(sources.items()))
    temporary = runs / (name + ".tmp")
    temporary.write_text(json.dumps(settings, ensure_ascii=False, indent=2))
    temporary.replace(runs / (name + ".json"))
    return name
