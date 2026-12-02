"""Local research records and reproducible run settings."""
import json
from datetime import datetime, timezone
from uuid import uuid4

from embeddings import MODEL, PREPROCESS, REVISION, WEIGHTS_FILE
from graph import SEED, TAG_WEIGHT, TOPIC_NEIGHBORS
from reels import STATE

def save_run(sources, weights, k, resolution, tuning=None, grouping="auto"):
    name = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
    runs = STATE / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    settings = {"sources": sources, "model": MODEL, "revision": REVISION,
                "encoder_file": WEIGHTS_FILE, "preprocessing": PREPROCESS, "weights": weights,
                "clustering": "louvain-reciprocal-rank", "resolution": resolution,
                "topic_neighbors": TOPIC_NEIGHBORS, "neighbors": k, "layout": "tsne-cosine",
                "perplexity_rule": "min(20, scored_count / 3, scored_count - 1)", "layout_seed": SEED}
    settings["tuning"] = tuning or {"method": "manual"}
    if grouping == "tag":
        settings.update(clustering="csv-tag", tag_weight=TAG_WEIGHT, layout="separate-tag-clouds", resolution=None)
    if len(sources) == 1:
        settings["csv"], settings["csv_sha256"] = next(iter(sources.items()))
    temporary = runs / (name + ".tmp")
    temporary.write_text(json.dumps(settings, ensure_ascii=False, indent=2))
    temporary.replace(runs / (name + ".json"))
    return name
