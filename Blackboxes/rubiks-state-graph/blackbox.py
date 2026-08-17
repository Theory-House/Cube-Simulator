"""The plug: metadata plus actions, and nothing else.

Every action here is glue. It reads strings, calls the core, and shapes the answer
for two audiences at once -- ``data`` for the dashboard's SVG, ``text`` for a
terminal. No cube logic lives in this file, which is why the core can be lifted
out of the repo and used somewhere neither front end exists.

One convention worth knowing, because it is what makes the panel possible: every
argument that names a state goes through ``state_from``, which accepts a move
sequence (``R U R'``), a 54-character facelet string, or the word ``solved``. So
the same action serves a person typing moves and a click handler passing back the
facelets of the node they clicked.
"""

from __future__ import annotations

from blackbox_contract import Result, action, define_blackbox
from rubiks_state_graph import (
    DEFAULT_MAX_NODES,
    FACES,
    METRICS,
    SOLVED,
    ascii_net,
    ball,
    neighbours as one_move_away,
    radial,
    shortest_path,
    state_from,
)

_STATE_HELP = "a move sequence like R U R', a 54-facelet string, or 'solved'"
_FACES_HELP = f"which faces may turn, e.g. UR or 'U R F' (out of {FACES})"
_METRIC_HELP = f"{' | '.join(METRICS)} -- which turns of a face count as one move"


@action(
    help={
        "origin": _STATE_HELP,
        "depth": "how many moves out to expand",
        "faces": _FACES_HELP,
        "metric": _METRIC_HELP,
        "max_nodes": "refuse to build a graph bigger than this",
    }
)
def explore(
    *origin: str,
    depth: int = 3,
    faces: str = FACES,
    metric: str = "quarter",
    max_nodes: int = DEFAULT_MAX_NODES,
) -> Result:
    """Expand every state within a few moves of one state."""
    start = state_from(" ".join(origin))
    around = ball(start, depth=depth, faces=faces, metric=metric, max_nodes=max_nodes)
    points = radial(around.nodes)

    return Result(
        data={
            "origin": start,
            "depth": depth,
            "faces": faces.upper(),
            "metric": metric,
            "moves": list(around.moves),
            "nodes": [
                {
                    "id": node.id,
                    "depth": node.depth,
                    "facelets": node.facelets,
                    "move": node.move,
                    "parent": node.parent,
                    "path": " ".join(node.path),
                    "x": points[node.id][0],
                    "y": points[node.id][1],
                }
                for node in around.nodes
            ],
            "edges": [
                {"source": edge.source, "target": edge.target, "move": edge.move, "kind": edge.kind}
                for edge in around.edges
            ],
            "shells": list(around.shells),
            "closed": around.closed,
            "truncatedEdges": around.truncated_edges,
        },
        text=_describe(around),
    )


@action(help={"origin": _STATE_HELP, "faces": _FACES_HELP, "metric": _METRIC_HELP})
def neighbours(*origin: str, faces: str = FACES, metric: str = "quarter") -> Result:
    """List every state exactly one move away."""
    start = state_from(" ".join(origin))
    found = one_move_away(start, faces=faces, metric=metric)

    lines = [f"  {len(found)} states one move from here", ""]
    lines += [
        f"    {move:<3}  {facelets}{'   (solved)' if facelets == SOLVED else ''}"
        for move, facelets in found
    ]

    return Result(
        data={
            "origin": start,
            "moves": [move for move, _ in found],
            "neighbours": [
                {"move": move, "facelets": facelets, "solved": facelets == SOLVED}
                for move, facelets in found
            ],
        },
        text="\n".join(lines),
    )


@action(
    help={
        "start": _STATE_HELP,
        "goal": _STATE_HELP,
        "faces": _FACES_HELP,
        "metric": _METRIC_HELP,
        "max_depth": "give up beyond this many moves",
    }
)
def path(
    start: str,
    goal: str,
    /,
    *,
    faces: str = FACES,
    metric: str = "quarter",
    max_depth: int = 8,
) -> Result:
    """Find a shortest move sequence between two states."""
    origin, destination = state_from(start), state_from(goal)
    route = shortest_path(
        origin, destination, faces=faces, metric=metric, max_depth=max_depth
    )

    plural = "" if route.distance == 1 else "s"
    summary = f"  {route.distance} move{plural}: {' '.join(route.moves) or '(already there)'}"

    return Result(
        data={
            "start": origin,
            "goal": destination,
            "distance": route.distance,
            "moves": list(route.moves),
            "states": list(route.states),
            "explored": route.explored,
        },
        text=f"{summary}\n  {route.explored} states searched\n\n{ascii_net(destination)}",
    )


def _describe(around) -> str:
    """The terminal rendering of a ball: the shells, the totals, the centre."""
    shells = "  ".join(
        f"{depth}:{count}" for depth, count in enumerate(around.shells)
    )
    kinds = sum(1 for edge in around.edges if edge.kind == "cross")

    lines = [
        f"  {len(around.nodes)} states within {around.depth} moves"
        f" of here, over {len(around.moves)} moves",
        f"  by distance   {shells}",
        f"  edges         {len(around.edges)}"
        f"  ({len(around.edges) - kinds} tree, {kinds} cross,"
        f" {around.truncated_edges} leaving)",
    ]
    if around.closed:
        lines.append("  closed        these moves reach nothing else, ever")
    return "\n".join(lines) + "\n\n" + ascii_net(around.origin)


BLACKBOX = define_blackbox(
    id="rubiks-state-graph",
    name="Rubik's State Graph",
    description="The cube as a graph: states are nodes, moves are edges, one ball at a time.",
    author="fadel",
    version="0.1.0",
    icon="🕸️",
    tags=["cube", "graph", "state-space"],
    actions=[explore, neighbours, path],
)
