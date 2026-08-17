"""The state graph: states are nodes, single moves are edges.

The whole graph has 43,252,003,274,489,856,000 nodes, so nobody is ever going to
hold it. What you can hold is a **ball**: pick one state, pick a depth, and expand
every state reachable within that many moves. That is small enough to draw and
big enough to show real structure, and moving the centre is how you travel.

How fast a ball grows is the entire design constraint. Six faces, quarter turns:

    depth   0    1     2      3       4        5
    nodes   1   13   127   1195   11206   105046

which is why :func:`ball` takes a ``max_nodes`` budget and refuses rather than
quietly spending four minutes building something the browser can't draw. Turning
fewer faces is the other lever, and the more interesting one: two faces stay
drawable out to depth 6 or 7.
"""

from __future__ import annotations

from dataclasses import dataclass

from .cube import FACES, SOLVED, apply_move, generators, invert

#: The ball that ``explore`` builds by default is bounded by this many nodes.
DEFAULT_MAX_NODES = 4000

#: ``shortest_path`` gives up beyond this many states, rather than swapping.
DEFAULT_MAX_VISITED = 400_000


@dataclass(frozen=True, slots=True)
class Node:
    """One state, and how the search first arrived at it."""

    id: int
    """Index in breadth-first order. 0 is always the origin."""

    depth: int
    """Distance from the origin in moves -- exactly ``len(path)``."""

    facelets: str
    move: str | None
    """The move that first reached this state, or ``None`` at the origin."""

    parent: int | None
    path: tuple[str, ...]
    """A shortest move sequence from the origin to here."""


@dataclass(frozen=True, slots=True)
class Edge:
    """One move, joining two states that are both inside the ball.

    Undirected: applying ``move`` at ``source`` gives ``target``, and because every
    move set is closed under inverse, the way back is always available too.
    """

    source: int
    target: int
    move: str
    kind: str
    """``tree`` if this is how the search discovered one of them, else ``cross``."""


@dataclass(frozen=True, slots=True)
class Ball:
    """Every state within ``depth`` moves of ``origin``."""

    origin: str
    depth: int
    moves: tuple[str, ...]
    nodes: tuple[Node, ...]
    edges: tuple[Edge, ...]
    shells: tuple[int, ...]
    """How many states at exactly distance 0, 1, 2, ... from the origin."""

    closed: bool
    """True when a layer came up empty: this ball is *everything* these moves reach."""

    truncated_edges: int
    """Edges leading out of the ball, counted and dropped -- the ragged rim."""

    @property
    def tree_edges(self) -> int:
        return sum(1 for edge in self.edges if edge.kind == "tree")


@dataclass(frozen=True, slots=True)
class Path:
    """A shortest route between two states."""

    moves: tuple[str, ...]
    states: tuple[str, ...]
    """Every state along the way, starting at the start and ending at the goal."""

    explored: int

    @property
    def distance(self) -> int:
        return len(self.moves)


def neighbours(state: str, faces: str = FACES, metric: str = "quarter") -> list[tuple[str, str]]:
    """Every state exactly one move from ``state``, as ``(move, facelets)`` pairs."""
    return [(move, apply_move(state, move)) for move in generators(faces, metric)]


def ball(
    origin: str = SOLVED,
    depth: int = 3,
    faces: str = FACES,
    metric: str = "quarter",
    max_nodes: int = DEFAULT_MAX_NODES,
) -> Ball:
    """Expand every state within ``depth`` moves of ``origin``.

    :raises ValueError: for a negative depth, a nonsense move set, or a ball that
        would exceed ``max_nodes`` -- the last one names both ways out, because
        "too big" without "so do this instead" is a useless error.
    """
    if depth < 0:
        raise ValueError(f"depth must be 0 or more (got {depth})")
    if max_nodes < 1:
        raise ValueError(f"max-nodes must be at least 1 (got {max_nodes})")

    moves = generators(faces, metric)

    nodes = [Node(id=0, depth=0, facelets=origin, move=None, parent=None, path=())]
    index = {origin: 0}
    shells = [1]
    frontier = [0]
    closed = False

    for level in range(1, depth + 1):
        discovered: list[int] = []
        for parent in frontier:
            state = nodes[parent].facelets
            for move in moves:
                child = apply_move(state, move)
                if child in index:
                    continue
                if len(nodes) >= max_nodes:
                    raise ValueError(
                        f"more than {max_nodes} states within {depth} moves of here -- "
                        f"lower the depth, turn fewer faces, or raise max-nodes"
                    )
                index[child] = len(nodes)
                discovered.append(len(nodes))
                nodes.append(
                    Node(
                        id=len(nodes),
                        depth=level,
                        facelets=child,
                        move=move,
                        parent=parent,
                        path=nodes[parent].path + (move,),
                    )
                )

        if not discovered:
            # These moves reach nothing new, so the ball is the whole subgroup.
            closed = True
            break

        shells.append(len(discovered))
        frontier = discovered

    edges, truncated = _edges(nodes, index, moves)

    return Ball(
        origin=origin,
        depth=depth,
        moves=moves,
        nodes=tuple(nodes),
        edges=edges,
        shells=tuple(shells),
        closed=closed,
        truncated_edges=truncated,
    )


def _edges(
    nodes: list[Node], index: dict[str, int], moves: tuple[str, ...]
) -> tuple[tuple[Edge, ...], int]:
    """Every edge with both ends inside the ball, plus a count of the ones without.

    Each edge turns up twice, once from each end, because every move set is closed
    under inverse. Keeping only the direction that runs from the lower id to the
    higher one deduplicates them without a set of frozensets.
    """
    edges: list[Edge] = []
    truncated = 0

    for node in nodes:
        for move in moves:
            other = index.get(apply_move(node.facelets, move))
            if other is None:
                truncated += 1
                continue
            if other <= node.id:
                continue  # the same edge, seen from the far end
            tree = nodes[other].parent == node.id or node.parent == other
            edges.append(
                Edge(
                    source=node.id,
                    target=other,
                    move=move,
                    kind="tree" if tree else "cross",
                )
            )

    return tuple(edges), truncated


def shortest_path(
    start: str,
    goal: str,
    faces: str = FACES,
    metric: str = "quarter",
    max_depth: int = 8,
    max_visited: int = DEFAULT_MAX_VISITED,
) -> Path:
    """Find a shortest move sequence from ``start`` to ``goal``.

    Bidirectional breadth-first search: two balls grown towards each other, the
    smaller one expanded each round, which turns one ball of radius ``d`` into two
    of radius ``d/2`` and is the difference between seconds and days.

    This is **not a solver**. It is optimal, but only out to ``max_depth``, and
    eight quarter turns is about where a laptop stops being amused. A real solver
    (Kociemba, Thistlethwaite, IDA*) is a different black box, and a good one.

    :raises ValueError: if the two states are not connected within ``max_depth``,
        or the search outgrows ``max_visited``.
    """
    if max_depth < 0:
        raise ValueError(f"max-depth must be 0 or more (got {max_depth})")

    moves = generators(faces, metric)

    if start == goal:
        return Path(moves=(), states=(start,), explored=1)

    ahead = {start: ()}
    behind = {goal: ()}
    ahead_seen: dict[str, tuple[str, ...]] = dict(ahead)
    behind_seen: dict[str, tuple[str, ...]] = dict(behind)
    reach = 0

    while reach < max_depth:
        forwards = len(ahead) <= len(behind)
        layer, seen, other = (
            (ahead, ahead_seen, behind_seen) if forwards else (behind, behind_seen, ahead_seen)
        )

        grown: dict[str, tuple[str, ...]] = {}
        for state, path in layer.items():
            for move in moves:
                nxt = apply_move(state, move)
                if nxt in seen or nxt in grown:
                    continue
                grown[nxt] = path + (move,)
                visited = len(ahead_seen) + len(behind_seen) + len(grown)

                # Meeting the far side mid-layer is safe to return on: no route
                # shorter than this one can exist, or an earlier layer would have
                # closed on it. The proof is the reason bidirectional BFS is worth
                # the bookkeeping.
                met = other.get(nxt)
                if met is not None:
                    forward, backward = (grown[nxt], met) if forwards else (met, grown[nxt])
                    return _join(start, forward, backward, visited)

                if visited > max_visited:
                    raise ValueError(
                        f"gave up after {max_visited} states -- lower max-depth, "
                        "or turn fewer faces"
                    )

        if not grown:
            raise ValueError(
                "these two states are not connected by those moves at all -- "
                "turning more faces would join them"
            )

        seen.update(grown)
        if forwards:
            ahead = grown
        else:
            behind = grown
        reach += 1

    raise ValueError(
        f"no route within {max_depth} moves -- raise max-depth (slowly: each move "
        "multiplies the work) or check the two states are what you meant"
    )


def _join(
    start: str, forward: tuple[str, ...], backward: tuple[str, ...], explored: int
) -> Path:
    """Stitch the two halves of a bidirectional search into one path.

    The backward half was walked *from the goal*, so it has to be reversed and
    every move inverted before it can be walked *to* the goal.
    """
    moves = forward + tuple(invert(move) for move in reversed(backward))

    states = [start]
    for move in moves:
        states.append(apply_move(states[-1], move))

    return Path(moves=moves, states=tuple(states), explored=explored)


__all__ = [
    "Ball",
    "DEFAULT_MAX_NODES",
    "Edge",
    "Node",
    "Path",
    "ball",
    "neighbours",
    "shortest_path",
]
