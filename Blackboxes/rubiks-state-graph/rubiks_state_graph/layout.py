"""Where to draw each node.

A ball has one honest picture: concentric rings, one per depth, so that **distance
from the selected state is literally the radius**. Nothing else about a state is
worth spending a spatial dimension on -- there is no natural "position" for a cube
state, so any layout that pretends otherwise is decoration.

Within a ring, nodes are placed by the classic radial tree rule: the origin owns
the full circle, and every node hands its angular wedge down to its children in
proportion to how much of the tree hangs off each. Siblings end up adjacent, so
subtrees read as wedges, and the edges that *aren't* tree edges draw as chords
across the rings -- which is exactly the structure you came to see, because a
chord is a pair of different move sequences arriving at the same state.

This lives in Python, not in the panel, for two reasons: it is pure arithmetic
with an obvious right answer, so it can be tested; and it means the panel stays a
renderer instead of quietly becoming the second place the model lives.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from .graph import Node

#: Coordinates are rounded to this many places. Five is far finer than any screen
#: and roughly halves the JSON.
PRECISION = 5


def radial(nodes: Sequence[Node]) -> tuple[tuple[float, float], ...]:
    """Place every node in the unit disc, indexed by node id.

    The origin sits at ``(0, 0)`` and the outermost ring at radius 1.

    :raises ValueError: if handed nothing to place.
    """
    if not nodes:
        raise ValueError("there is nothing to lay out")

    children: list[list[int]] = [[] for _ in nodes]
    for node in nodes:
        if node.parent is not None:
            children[node.parent].append(node.id)

    weights = _leaf_weights(nodes, children)

    # A ball that closed early has fewer rings than the requested depth, so scale
    # by what was actually found -- otherwise a closed ball draws as a small blob
    # in the middle of an empty circle.
    span = max(node.depth for node in nodes)

    angles = [0.0] * len(nodes)
    wedges: list[tuple[float, float]] = [(0.0, 2 * math.pi)] * len(nodes)

    # Forward pass. Breadth-first order guarantees a parent is positioned before
    # any of its children need its wedge.
    for node in nodes:
        start, end = wedges[node.id]
        angles[node.id] = (start + end) / 2

        mine = children[node.id]
        if not mine:
            continue
        total = sum(weights[child] for child in mine)
        cursor = start
        for child in mine:
            width = (end - start) * weights[child] / total
            wedges[child] = (cursor, cursor + width)
            cursor += width

    placed = []
    for node in nodes:
        radius = node.depth / span if span else 0.0
        # The `+ 0.0` is not noise: without it the origin comes out as -0.0, which
        # is a perfectly good float and an ugly thing to ship in JSON.
        placed.append(
            (
                round(radius * math.cos(angles[node.id]), PRECISION) + 0.0,
                round(radius * math.sin(angles[node.id]), PRECISION) + 0.0,
            )
        )
    return tuple(placed)


def _leaf_weights(nodes: Sequence[Node], children: Sequence[Sequence[int]]) -> list[int]:
    """How many leaves hang off each node, itself included if it is one.

    Walking the nodes backwards is a valid post-order here without building one:
    breadth-first numbering always puts a parent before its children, so in
    reverse every child is finished before its parent is reached.
    """
    weights = [0] * len(nodes)
    for node in reversed(nodes):
        if not children[node.id]:
            weights[node.id] = 1
        if node.parent is not None:
            weights[node.parent] += weights[node.id]
    return weights


__all__ = ["PRECISION", "radial"]
