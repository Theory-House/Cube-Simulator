"""The Rubik's cube as a graph: states are nodes, single moves are edges.

Three modules, in the order they build on each other:

- :mod:`~rubiks_state_graph.cube` -- what a state is and how a move changes it
- :mod:`~rubiks_state_graph.graph` -- the ball around a state, and routes between two
- :mod:`~rubiks_state_graph.layout` -- where to draw the result

Pure functions and plain dataclasses throughout. Nothing here prints, reads argv,
opens a socket or imports a front end, which is what lets the same code answer a
terminal and a browser tab -- and lets you ``pip install`` this folder and use it
somewhere neither exists.

    >>> from rubiks_state_graph import ball, state_from
    >>> around = ball(state_from("R U R'"), depth=1, faces="UR")
    >>> len(around.nodes)
    5
"""

from __future__ import annotations

from .cube import (
    FACES,
    METRICS,
    MOVES,
    SOLVED,
    apply_move,
    apply_moves,
    ascii_net,
    generators,
    invert,
    parse_moves,
    state_from,
    validate,
)
from .graph import (
    DEFAULT_MAX_NODES,
    Ball,
    Edge,
    Node,
    Path,
    ball,
    neighbours,
    shortest_path,
)
from .layout import radial

__all__ = [
    "Ball",
    "DEFAULT_MAX_NODES",
    "Edge",
    "FACES",
    "METRICS",
    "MOVES",
    "Node",
    "Path",
    "SOLVED",
    "apply_move",
    "apply_moves",
    "ascii_net",
    "ball",
    "generators",
    "invert",
    "neighbours",
    "parse_moves",
    "radial",
    "shortest_path",
    "state_from",
    "validate",
]
