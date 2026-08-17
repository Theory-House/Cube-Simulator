"""A cube state, and the moves that turn one state into another.

A state is a **54-character facelet string** in the standard `URFDLB` order: the
nine U facelets, then R, F, D, L, B, each read row by row as you look straight at
that face. The solved cube is ``"UUUUUUUUURRRRRRRRR..."``.

That representation is chosen for one reason: it is *canonical*. Two identical
cube states produce the same string, so a plain ``dict`` deduplicates nodes for
free, which is the whole game when you are walking a graph of 4.3 x 10^19 states.
It is also the notation everybody else uses, so a state pasted in from another
program means the same thing here.

The interesting part of this module is that **the move tables are derived, not
typed in**. Hand-writing six 20-facelet permutations is a reliable way to get one
sticker wrong in a way that no casual test notices and every graph silently
inherits. So instead each facelet is given its real position in space and the
direction it faces, a turn is an honest 90-degree rotation, and the permutation
falls out of asking where each sticker landed. The geometry is checked against
the known corner and edge facelet tables in the tests.

    >>> from rubiks_state_graph.cube import SOLVED, apply_moves
    >>> apply_moves(SOLVED, ["R", "R", "R"]) == apply_moves(SOLVED, ["R'"])
    True
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

#: Face order of the facelet string. U 0-8, R 9-17, F 18-26, D 27-35, L 36-44, B 45-53.
FACES = "URFDLB"

#: A cube with every face its own colour.
SOLVED = "".join(face * 9 for face in FACES)

#: How each face is laid out in space, looking straight at it from outside:
#: its outward normal, the direction of increasing column, the direction of
#: increasing row. Coordinates are x right, y up, z towards the front.
#:
#: The conventions here are the standard ones, and they are load-bearing: U is
#: read with the back row first, D with the front row first, and B is read from
#: behind (so its columns run right to left in world terms).
_AXES: dict[str, tuple[tuple[int, int, int], ...]] = {
    #     outward normal   +column      +row
    "U": ((0, 1, 0), (1, 0, 0), (0, 0, 1)),
    "R": ((1, 0, 0), (0, 0, -1), (0, -1, 0)),
    "F": ((0, 0, 1), (1, 0, 0), (0, -1, 0)),
    "D": ((0, -1, 0), (1, 0, 0), (0, 0, -1)),
    "L": ((-1, 0, 0), (0, 0, 1), (0, -1, 0)),
    "B": ((0, 0, -1), (-1, 0, 0), (0, -1, 0)),
}

#: A clockwise quarter turn of each face, as seen from *outside* that face, applied
#: to a vector. Every one of these is a -90 degree rotation about the face's own
#: outward normal under the right-hand rule -- the sign is what makes "clockwise"
#: mean clockwise to somebody looking at the face rather than through it.
_ROTATIONS = {
    "U": lambda x, y, z: (-z, y, x),
    "R": lambda x, y, z: (x, z, -y),
    "F": lambda x, y, z: (y, -x, z),
    "D": lambda x, y, z: (z, y, -x),
    "L": lambda x, y, z: (x, -z, y),
    "B": lambda x, y, z: (-y, x, z),
}

Vector = tuple[int, int, int]


def _geometry() -> list[tuple[Vector, Vector]]:
    """Where each of the 54 facelets sits, and which way it faces.

    Index i of the facelet string is at ``_GEOMETRY[i] == (position, normal)``.
    The position is the little cube it is stuck to, in {-1, 0, 1}^3.
    """
    placed: list[tuple[Vector, Vector]] = []
    for face in FACES:
        normal, across, down = _AXES[face]
        for row in range(3):
            for column in range(3):
                position = tuple(
                    normal[axis] + across[axis] * (column - 1) + down[axis] * (row - 1)
                    for axis in range(3)
                )
                placed.append((position, normal))  # type: ignore[arg-type]
    return placed


_GEOMETRY = _geometry()
_SLOTS = {slot: index for index, slot in enumerate(_GEOMETRY)}


def _turn(face: str) -> tuple[int, ...]:
    """The facelet permutation of one clockwise quarter turn of ``face``.

    Returned in *source* form: ``new[i] = old[perm[i]]``, which is the form that
    makes applying a move a one-line join.
    """
    rotate = _ROTATIONS[face]
    normal = _AXES[face][0]
    axis = next(i for i, component in enumerate(normal) if component)

    permutation = list(range(54))
    for source, (position, facing) in enumerate(_GEOMETRY):
        if position[axis] != normal[axis]:
            continue  # not in the turning layer
        destination = _SLOTS[(rotate(*position), rotate(*facing))]
        permutation[destination] = source
    return tuple(permutation)


def _then(first: Sequence[int], second: Sequence[int]) -> tuple[int, ...]:
    """The permutation of doing ``first`` and then ``second``."""
    return tuple(first[index] for index in second)


def _build_moves() -> dict[str, tuple[int, ...]]:
    table: dict[str, tuple[int, ...]] = {}
    for face in FACES:
        quarter = _turn(face)
        table[face] = quarter
        table[f"{face}2"] = _then(quarter, quarter)
        table[f"{face}'"] = _then(_then(quarter, quarter), quarter)
    return table

#: Every legal move, as a facelet permutation. 18 of them: three per face.
MOVES = _build_moves()

#: What the three modifiers do to a face letter.
_MODIFIERS = {"": "", "2": "2", "'": "'", "’": "'", "i": "'", "-": "'", "3": "'"}

#: Which turns of one face each metric allows. Every set is closed under inverse,
#: which is what lets the graph treat its edges as undirected.
METRICS: dict[str, tuple[str, ...]] = {
    "quarter": ("", "'"),
    "half": ("", "2", "'"),
    "square": ("2",),
}


def validate(facelets: str) -> str:
    """Check a facelet string and return it unchanged.

    Deliberately does *not* check that the state is reachable on a real cube. An
    unsolvable arrangement is still a perfectly good node of a graph, and deciding
    reachability is a solver's job, not a validator's.

    :raises ValueError: if it isn't 54 characters of ``URFDLB``, nine of each.
    """
    if not isinstance(facelets, str):
        raise ValueError(f"a state must be a string of 54 facelets (got {type(facelets).__name__})")
    if len(facelets) != 54:
        raise ValueError(f"a state is 54 facelets long (got {len(facelets)})")

    illegal = sorted(set(facelets) - set(FACES))
    if illegal:
        raise ValueError(
            f"a state may only contain {' '.join(FACES)} (found {' '.join(illegal)})"
        )

    wrong = [face for face in FACES if facelets.count(face) != 9]
    if wrong:
        counts = ", ".join(f"{face}x{facelets.count(face)}" for face in wrong)
        raise ValueError(f"every colour appears exactly nine times ({counts})")

    return facelets


def apply_move(facelets: str, move: str) -> str:
    """Turn one face. ``move`` is a single token like ``R``, ``R2`` or ``R'``.

    :raises ValueError: on a move this cube doesn't have.
    """
    permutation = MOVES.get(move)
    if permutation is None:
        raise ValueError(f'"{move}" is not a move -- try one of {" ".join(sorted(MOVES))}')
    return "".join(facelets[index] for index in permutation)


def apply_moves(facelets: str, moves: Iterable[str]) -> str:
    """Turn several faces in order."""
    for move in moves:
        facelets = apply_move(facelets, move)
    return facelets


def invert(move: str) -> str:
    """``R`` -> ``R'``, ``R'`` -> ``R``, ``R2`` -> ``R2``."""
    if move.endswith("2"):
        return move
    return move[0] if move.endswith("'") else f"{move}'"


def parse_moves(text: str) -> tuple[str, ...]:
    """Read a move sequence written the way people actually write one.

    Accepts ``R U R' U'``, ``R,U,R',U'``, ``RUR'U'`` is *not* accepted (it is
    ambiguous once wide moves exist), lowercase faces, and ``'``, ``i``, ``-`` or
    ``3`` for an inverse -- the last three because a shell that eats apostrophes
    shouldn't stop you typing a move.

    :raises ValueError: naming the token it could not read.
    """
    tokens = text.replace(",", " ").split()
    moves: list[str] = []

    for token in tokens:
        face = token[0].upper()
        modifier = _MODIFIERS.get(token[1:].lower())
        if face not in FACES or modifier is None or len(token) > 2:
            raise ValueError(
                f'"{token}" is not a move -- expected a face {" ".join(FACES)} '
                "optionally followed by ' or 2"
            )
        moves.append(f"{face}{modifier}")

    return tuple(moves)


def state_from(text: str) -> str:
    """Read a state however somebody chose to express it.

    One of three things:

    - empty, or ``solved`` -- the solved cube
    - 54 facelet characters -- taken as the state itself
    - anything else -- a move sequence, applied to the solved cube

    This is what lets the same argument accept ``R U R'`` typed in a terminal and
    a facelet string clicked in the dashboard.

    :raises ValueError: if it is neither a valid state nor a readable sequence.
    """
    text = text.strip()
    if not text or text.lower() == "solved":
        return SOLVED
    if len(text) == 54 and set(text) <= set(FACES):
        return validate(text)
    return apply_moves(SOLVED, parse_moves(text))


def generators(faces: str = FACES, metric: str = "quarter") -> tuple[str, ...]:
    """The move set to build a graph out of.

    :param faces: which faces may turn -- ``URFDLB``, ``"U R F"`` and ``u,r,f``
        all work. Restricting this is the main way to get a graph small enough to
        look at: two faces at depth 6 is a picture, six faces at depth 6 is
        876,000 nodes.
    :param metric: ``quarter`` (U, U'), ``half`` (U, U2, U') or ``square`` (U2
        only -- the squares subgroup, which is a strikingly different shape).
    :raises ValueError: on an unknown face or metric.
    """
    if metric not in METRICS:
        raise ValueError(f"metric must be one of {', '.join(METRICS)} (got {metric!r})")

    wanted = "".join(dict.fromkeys(faces.replace(",", " ").replace(" ", "").upper()))
    if not wanted:
        raise ValueError(f"name at least one face to turn, out of {' '.join(FACES)}")

    illegal = sorted(set(wanted) - set(FACES))
    if illegal:
        raise ValueError(
            f"{' '.join(illegal)} {'is' if len(illegal) == 1 else 'are'} not a face -- "
            f"faces are {' '.join(FACES)}"
        )

    # Ordered by FACES rather than by what the caller typed, so the same move set
    # always produces the same graph in the same order.
    return tuple(
        f"{face}{modifier}"
        for face in FACES
        if face in wanted
        for modifier in METRICS[metric]
    )


def ascii_net(facelets: str) -> str:
    """The cube unfolded, for a terminal.

            U U U
            U U U
            U U U
      L L L F F F R R R B B B
      ...
            D D D
    """
    def row(face: str, index: int) -> str:
        start = FACES.index(face) * 9 + index * 3
        return " ".join(facelets[start : start + 3])

    pad = " " * 8
    lines = [f"{pad}{row('U', index)}" for index in range(3)]
    lines += ["   ".join(row(face, index) for face in "LFRB") for index in range(3)]
    lines += [f"{pad}{row('D', index)}" for index in range(3)]
    return "\n".join(f"  {line}" for line in lines)


__all__ = [
    "FACES",
    "METRICS",
    "MOVES",
    "SOLVED",
    "apply_move",
    "apply_moves",
    "ascii_net",
    "generators",
    "invert",
    "parse_moves",
    "state_from",
    "validate",
]
