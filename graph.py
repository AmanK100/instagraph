"""Build the network of shared reel labels and place its topic clusters."""
import colorsys
from collections import defaultdict
from itertools import combinations
import math
import textwrap

import networkx as nx
import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage

from reels import HUMAN, human_labels

SEED = 19
NODE_GAP = 22
CLUSTER_GAP = 75
OFFENSIVE_RED = "#b91c1c"
COLOR_FAMILY_MIN_SIMILARITY = 0.30


def spaced_positions(ids, points, diameters, gap=NODE_GAP, sides=None):
    """Keep projected positions where possible; move crowded nodes to nearby free space."""
    golden_angle = math.pi * (3 - math.sqrt(5))
    positions = {}
    for rid, (anchor_x, anchor_y) in zip(ids, points):
        x, y = anchor_x, anchor_y
        attempt = 0
        side = sides.get(rid, 0) if sides else 0
        # Allow neighboring clusters to wrap around each other across the center line.
        stretch = 1.5 if side < 0 else 1
        while side * x < 0 or any(
            math.hypot(x - px, y - py) < (diameters[rid] + diameters[other]) / 2 + gap
            for other, (px, py) in positions.items()
        ):
            attempt += 1
            radius = gap * math.sqrt(attempt)
            x = anchor_x + stretch * radius * math.cos(attempt * golden_angle)
            y = anchor_y + radius * math.sin(attempt * golden_angle)
        positions[rid] = (x, y)
    return positions


def cluster_positions(ids, primary, network, diameters, isolated_titles, offensive):
    """Pack topic regions around the ForceAtlas2 group centers with clearance for every node."""
    if not ids:
        return {}, {}
    if network.number_of_edges():
        # LinLog evaluates log1p(d) / d on the zero diagonal before discarding self-forces.
        with np.errstate(invalid="ignore", divide="ignore"):
            points = nx.forceatlas2_layout(network, weight="weight", linlog=True, seed=SEED)
    else:
        points = nx.circular_layout(network)
    projected = nx.rescale_layout(np.array([points[i] for i in range(len(ids))], dtype=float),
                                  scale=max(220, 85 * math.sqrt(len(ids))))
    regions = defaultdict(list)
    for i, term in enumerate(primary):
        # A reel without a recurring label occupies an independent neutral spot.
        regions[term if term is not None else i].append(i)
    anchors, widths, offsets = {}, {}, {}
    headings = {}
    for region, indices in regions.items():
        center = projected[indices].mean(axis=0)
        anchors[region] = center
        local = projected[indices] - center
        names = [ids[i] for i in indices]
        max_radius = max(diameters[rid] for rid in names) * math.sqrt(len(names)) / 2
        extent = np.linalg.norm(local, axis=1).max()
        local *= min(1, max_radius / max(extent, 1))
        packed = spaced_positions(names, local, diameters)
        # Recenter after collision correction so the envelope fits the actual cloud.
        midpoint = np.mean(list(packed.values()), axis=0)
        radius_heading = 0
        caption = region if isinstance(region, str) else isolated_titles.get(region)
        if caption:
            # Include the caption in the packed region so neighboring titles and reels stay clear.
            size = min(78, 54 + 4 * math.sqrt(len(indices)))
            lines = textwrap.wrap(caption, width=16)
            half_height = size * .65 * len(lines)
            half_width = size * .42 * max(map(len, lines))
            top = min(y - diameters[rid] / 2 for rid, (_, y) in packed.items()) - 16
            heading_y = top - half_height
            bottom = max(y + diameters[rid] / 2 for rid, (_, y) in packed.items())
            midpoint[1] = (top - 2 * half_height + bottom) / 2
            dy = heading_y - midpoint[1]
            radius_heading = math.hypot(half_width, abs(dy) + half_height)
            headings[region] = {"label": "\n".join(lines), "font_size": size,
                                "first_reel": names[0], "dy": dy}
        offsets[region] = {rid: np.asarray(point) - midpoint for rid, point in packed.items()}
        node_radius = max(np.linalg.norm(point) + diameters[rid] / 2
                          for rid, point in offsets[region].items())
        widths[region] = 2 * max(radius_heading, node_radius)
    order = sorted(regions, key=widths.get, reverse=True)
    # Pack both sets together so adjacent topics can fill the space around dark humor.
    flagged = [g for g in order if g in offensive]
    others = [g for g in order if g not in offensive]
    if flagged and others:
        flagged.sort(key=lambda g: g != "dark humor")
        order = flagged + others
        sides = {g: 1 if g in offensive else -1 for g in order}
        inner = flagged[0]
        anchors[inner] = (0, 0)
        for g in flagged[1:]:
            anchors[g] = (widths[inner] / 2, anchors[g][1] / 2)
        # Estimate the radius of the other topics from their combined area.
        radius = math.sqrt(sum(widths[g] ** 2 for g in others)) / 2
        for g in others:
            x, y = anchors[g]
            anchors[g] = (min(0, x - radius), y)
    else:
        sides = None
    centers = spaced_positions(order, [anchors[g] for g in order], widths, gap=CLUSTER_GAP, sides=sides)
    positions = {rid: centers[g] + point for g in regions for rid, point in offsets[g].items()}
    for term, heading in headings.items():
        x, y = centers[term]
        heading["position"] = {"x": float(x), "y": float(y + heading.pop("dy"))}
    return positions, headings


def build_graph(reels, diameters, offensive=frozenset()):
    ids = list(reels)
    labels = [human_labels(row.get(HUMAN, "")) for row in reels.values()]
    candidates = defaultdict(list)
    for i, terms in enumerate(labels):
        for term in terms:
            candidates[term].append(i)
    members = {term: indices for term, indices in sorted(candidates.items(),
               key=lambda item: (-len(item[1]), item[0])) if len(indices) >= 2}
    palette = colors(members)
    classes = {term: f"topic-{i}" for i, term in enumerate(members)}
    edges = defaultdict(list)
    for term, indices in members.items():
        for pair in combinations(indices, 2):
            edges[pair].append(term)
    network = nx.Graph()
    network.add_nodes_from(range(len(ids)))
    network.add_weighted_edges_from((i, j, len(terms)) for (i, j), terms in edges.items())
    topics = {rid: [term for term in terms if term in members] for rid, terms in zip(ids, labels)}
    primary = []
    for rid, terms in zip(ids, labels):
        flagged = next((term for term in terms if term in offensive), None)
        primary.append(flagged or next(iter(topics[rid]), None))
    # Checked labels that occur only once still identify their own map regions.
    for term in primary:
        if term in offensive and term not in palette:
            palette[term] = "#c4cbd1"
    flagged_colors = dict.fromkeys(offensive, OFFENSIVE_RED)
    contrast = [flagged_colors.get(term, "#929292") for term in primary]
    isolated_titles = {i: reels[rid][HUMAN].strip() for i, rid in enumerate(ids)
                       if primary[i] is None and labels[i]}
    positions, headings = cluster_positions(ids, primary, network, diameters, isolated_titles, offensive)
    elements = []
    for i, rid in enumerate(ids):
        x, y = positions[rid]
        terms = topics[rid]
        elements.append({"data": {"id": rid, "label": rid, "topics": terms,
                                  "primary_topic": primary[i], "classification_color": contrast[i],
                                  "offensive": primary[i] in offensive, "color": palette.get(primary[i], "#566676")},
                         "classes": "reel " + " ".join(classes[t] for t in terms),
                         "position": {"x": float(x), "y": float(y)}})
    for (i, j), shared in sorted(edges.items()):
        terms = sorted(shared)
        start, end = palette[primary[i]], palette[primary[j]]
        # A lighter midpoint keeps the gradient visible even within a single-color cluster.
        mid = tuple(bytes.fromhex(palette[terms[0]][1:]))
        highlight = "#" + "".join(f"{round(c + (255 - c) * .55):02x}" for c in mid)
        edge = {"id": f"edge-{ids[i]}-{ids[j]}", "source": ids[i], "target": ids[j],
                "topics": terms, "gradient": f"{start} {highlight} {end}"}
        middle = flagged_colors.get(terms[0], "#bbbbbb")
        edge["classification_gradient"] = f"{contrast[i]} {middle} {contrast[j]}"
        elements.append({"data": edge, "classes": " ".join(classes[t] for t in terms)})
    for region, heading in headings.items():
        title_class = classes.get(region, f"solo-{heading['first_reel']}")
        elements.append({"data": {"id": "title-" + title_class, "label": heading["label"],
                                  "color": palette.get(region, "#c4cbd1"),
                                  "classification_color": flagged_colors.get(region, "#c4c4c4"), "font_size": heading["font_size"],
                                  "first_reel": heading["first_reel"]},
                         "classes": "map-title " + title_class, "position": heading["position"],
                         "selectable": False, "grabbable": False})
    return elements, topics, {term: len(idx) for term, idx in members.items()}, palette, classes


def colors(members):
    """Give topics with overlapping memberships related shades using Jaccard similarity."""
    groups = list(members)
    families = [groups] if groups else []
    if len(groups) > 1:
        labels = [set(indices) for indices in members.values()]
        distances = [1 - len(a & b) / len(a | b) for a, b in combinations(labels, 2)]
        tree = linkage(distances, method="complete")
        labels = fcluster(tree, t=1 - COLOR_FAMILY_MIN_SIMILARITY, criterion="distance")
        members = {}
        for group, label in zip(groups, labels):
            members.setdefault(label, []).append(group)
        families = list(members.values())

    assigned = {}
    for i, family in enumerate(families):
        hue = (.98 + i * .61803398875) % 1
        for j, group in enumerate(family):
            lightness = .67 if len(family) == 1 else .52 + .28 * j / (len(family) - 1)
            rgb = colorsys.hls_to_rgb(hue, lightness, .76)
            assigned[group] = "#" + "".join(f"{round(c * 255):02x}" for c in rgb)
    return {group: assigned[group] for group in groups}
