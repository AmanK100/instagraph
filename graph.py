"""Build a display network from the full pairwise distance matrix."""
import hashlib
import math

import networkx as nx
import numpy as np
from sklearn.manifold import TSNE

from embeddings import combine

TOPIC_NEIGHBORS = 5
SEED = 19
PALETTE = ["#67dfc9", "#ff898e", "#94adff", "#f9c768", "#c99cf8", "#79cf92", "#efa4d6", "#7fd4ed"]


def topic_positions(distances):
    """Project the original semantic distances without feeding in the group labels."""
    size = len(distances)
    if size <= 2:
        return np.array([[-30., 0.], [30., 0.]])[:size]
    projection = TSNE(metric="precomputed", init="random", random_state=SEED,
                      perplexity=min(20, size / 3, size - 1), learning_rate="auto",
                      method="exact" if size < 200 else "barnes_hut")
    points = projection.fit_transform(distances.copy()).astype(float)
    points -= points.mean(axis=0)
    scale = max(170, 63 * math.sqrt(size))
    return points * scale / max(np.abs(points).max(), 1e-9)


def build_graph(reels, vectors, weights, k, resolution):
    ids, distances, active = combine(reels, vectors, weights)
    # Weight reciprocal choices more strongly than one-way neighbor relationships.
    topic_network = nx.Graph()
    topic_network.add_nodes_from(range(len(ids)))
    network = nx.Graph()
    neighbors = {}
    for i, rid in enumerate(ids):
        ranked = [int(j) for j in np.argsort(distances[i], kind="stable") if j != i]
        neighbors[rid] = [[ids[j], float(distances[i, j])] for j in ranked]
        for rank, j in enumerate(ranked[:TOPIC_NEIGHBORS], start=1):
            affinity = topic_network.get_edge_data(i, j, {}).get("weight", 0)
            topic_network.add_edge(i, j, weight=affinity + 1 / rank)
        for j in ranked[:k]:
            network.add_edge(rid, ids[j], distance=float(distances[i, j]))
    groups = nx.community.louvain_communities(topic_network, resolution=resolution, seed=SEED) if ids else []
    groups = sorted(groups, key=lambda group: (-len(group), min(group)))
    clusters = {ids[i]: f"Group {number}" for number, group in enumerate(groups, start=1) for i in group}
    positions = dict(zip(ids, topic_positions(distances)))
    elements = []
    missing = [rid for rid in reels if rid not in positions]
    columns = max(4, math.ceil(math.sqrt(len(missing) * 2)))
    bottom = max((y for x, y in positions.values()), default=0) + 115
    for i, rid in enumerate(missing):
        positions[rid] = ((i % columns - (columns - 1) / 2) * 42, bottom + (i // columns) * 42)
    for rid, row in reels.items():
        x, y = positions[rid]
        elements.append({"data": {"id": rid, "label": rid, "tag": row.get("Tag", "").strip() or "Untagged",
                                  "cluster": clusters.get(rid, "Unscored"), "scored": rid in clusters},
                         "position": {"x": float(x), "y": float(y)}})
    for a, b, attrs in network.edges(data=True):
        elements.append({"data": {"id": f"edge-{a}-{b}", "source": a, "target": b,
                                  "distance": attrs["distance"]}})
    return elements, neighbors, active


def colors(values):
    neutral = {"Unscored": "#566676", "Unclustered": "#99a6b7", "Untagged": "#8db4c2"}
    groups = sorted(set(values))
    palette = {}
    for index, group in enumerate(g for g in groups if g not in neutral):
        if index < len(PALETTE):
            palette[group] = PALETTE[index]
        else:
            hue = int(hashlib.sha1(group.encode()).hexdigest()[:6], 16) % 360
            palette[group] = f"hsl({hue}, 64%, 68%)"
    return {g: neutral.get(g) or palette[g] for g in groups}
