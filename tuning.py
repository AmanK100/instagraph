"""Use independent summary text as a proxy for topical similarity."""
import hashlib

import numpy as np
from scipy.stats import spearmanr

from embeddings import AI, HUMAN, DEFAULTS, IDENTITIES, identity


def tune_weights(rows, vectors):
    weights = dict(DEFAULTS)
    evidence = {}
    for field, prior in DEFAULTS.items():
        samples = {}
        for row in rows.values():
            value = row.get(field, "").strip()
            if field in IDENTITIES:
                value = identity(field, value)
            if not value:
                continue
            # Never compare a summary field against itself or a copied summary.
            for ref in (HUMAN, AI):
                summary = row.get(ref, "").strip()
                key = " ".join(summary.casefold().split())
                if ref != field and key and key != " ".join(value.casefold().split()):
                    samples.setdefault(key, (value, summary))
                    break
        n = len(samples)
        evidence[field] = {"paired": n, "agreement": None}
        if n < 6:
            continue
        # Bound pairwise work and make the subset independent of scroll order.
        keys = sorted(samples, key=lambda s: hashlib.sha256(s.encode()).digest())[:160]
        values, references = zip(*(samples[key] for key in keys))
        matrix = np.stack([vectors[t] for t in references])
        pairs = np.triu_indices(len(keys), 1)
        target = (matrix @ matrix.T)[pairs]
        if field in IDENTITIES:
            labels = np.asarray(values)
            observed = (labels[:, None] == labels)[pairs].astype(float)
        else:
            matrix = np.stack([vectors[t] for t in values])
            observed = (matrix @ matrix.T)[pairs]
        if np.ptp(observed) < 1e-6 or np.ptp(target) < 1e-6:
            continue
        agreement = float(spearmanr(observed, target).statistic)
        if not np.isfinite(agreement):
            continue
        # Shrink small samples toward their defaults. Limit the ten comment fields'
        # combined influence; retain semantic anchors even for weak agreement.
        if field == HUMAN:
            floor, ceiling = 10, 14
        elif field == AI:
            floor, ceiling = 2, 6
        else:
            floor, ceiling = 0, .2 if field.startswith("Top comment") else 2
        estimate = floor + (ceiling - floor) * max(0, agreement)
        reliability = len(keys) / (len(keys) + 24)
        weights[field] = round(prior + reliability * (estimate - prior), 4)
        evidence[field]["agreement"] = round(agreement, 4)
    return weights, {"method": "summary-agreement-v2", "fields": evidence}
