"""Build a display network from the full pairwise distance matrix."""
import hashlib
import math

import networkx as nx
import numpy as np
from sklearn.manifold import TSNE

from embeddings import combine

TOPIC_NEIGHBORS = 5
SEED = 19
NODE_GAP = 22
PALETTE = ["#ff6074", "#87c9ff", "#64db75", "#f1cf55", "#d879df", "#65d7c3",
           "#efa75f", "#ac94e8", "#aed56b", "#ed93ac", "#70a4d7"]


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
    scale = max(220, 85 * math.sqrt(size))
    return points * scale / max(np.abs(points).max(), 1e-9)


def spaced_positions(ids, points, diameters):
    """Keep projected positions where possible; move crowded nodes to nearby free space."""
    golden_angle = math.pi * (3 - math.sqrt(5))
    positions = {}
    for rid, (anchor_x, anchor_y) in zip(ids, points):
        x, y = anchor_x, anchor_y
        attempt = 0
        while any(math.hypot(x - px, y - py) < (diameters[rid] + diameters[other]) / 2 + NODE_GAP
                  for other, (px, py) in positions.items()):
            attempt += 1
            radius = NODE_GAP * math.sqrt(attempt)
            x = anchor_x + radius * math.cos(attempt * golden_angle)
            y = anchor_y + radius * math.sin(attempt * golden_angle)
        positions[rid] = (x, y)
    return positions


def build_graph(reels, vectors, weights, k, resolution, diameters):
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
    positions = spaced_positions(ids, topic_positions(distances), diameters)
    elements = []
    missing = [rid for rid in reels if rid not in positions]
    columns = max(4, math.ceil(math.sqrt(len(missing) * 2)))
    grid_size = max((diameters[rid] for rid in missing), default=0)
    pitch = grid_size + NODE_GAP
    bottom = max((y + diameters[rid] / 2 for rid, (_, y) in positions.items()), default=0)
    bottom += grid_size / 2 + NODE_GAP * 2
    for i, rid in enumerate(missing):
        positions[rid] = ((i % columns - (columns - 1) / 2) * pitch, bottom + (i // columns) * pitch)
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
    groups = sorted(set(values), key=lambda g: (0, int(g[6:])) if g.startswith("Group ") and g[6:].isdigit() else (1, g))
    palette = {}
    for index, group in enumerate(g for g in groups if g not in neutral):
        if index < len(PALETTE):
            palette[group] = PALETTE[index]
        else:
            hue = int(hashlib.sha1(group.encode()).hexdigest()[:6], 16) % 360
            palette[group] = f"hsl({hue}, 64%, 68%)"
    return {g: neutral.get(g) or palette[g] for g in groups}
