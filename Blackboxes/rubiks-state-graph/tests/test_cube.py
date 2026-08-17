"""The move tables are derived from geometry, so these tests check the geometry.

A wrong sticker in a move table is the worst kind of bug here: everything still
runs, every graph is still a graph, and every number it produces is quietly
fiction. So the cube is pinned from two directions -- against the corner and edge
facelet tables that every cube paper agrees on, and against group-theoretic facts
that only hold if all six moves are exactly right.
"""

from __future__ import annotations

import unittest

from rubiks_state_graph.cube import (
    FACES,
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
from rubiks_state_graph.cube import _GEOMETRY  # deliberately: this is the thing under test


def facelet(name: str) -> int:
    """``U9`` -> 8, ``B4`` -> 48. The naming used in the literature."""
    return FACES.index(name[0]) * 9 + int(name[1]) - 1


#: The standard corner facelet table: which three stickers sit on each corner,
#: listed clockwise looking at the corner. Independent of anything in the module.
CORNERS = ("U9 R1 F3", "U7 F1 L3", "U1 L1 B3", "U3 B1 R3",
           "D3 F9 R7", "D1 L9 F7", "D7 B9 L7", "D9 R9 B7")

#: And the edges.
EDGES = ("U6 R2", "U8 F2", "U4 L2", "U2 B2", "D6 R8", "D2 F8",
         "D4 L8", "D8 B8", "F6 R4", "F4 L6", "B6 L4", "B4 R6")


class Geometry(unittest.TestCase):
    """Does the derived 3D model agree with the published facelet tables?"""

    def test_stickers_of_a_cubie_share_a_position(self):
        for group in CORNERS + EDGES:
            names = group.split()
            positions = {_GEOMETRY[facelet(name)][0] for name in names}
            self.assertEqual(len(positions), 1, f"{group} is not one cubie: {positions}")

    def test_stickers_of_a_cubie_face_different_ways(self):
        for group in CORNERS + EDGES:
            normals = {_GEOMETRY[facelet(name)][1] for name in group.split()}
            self.assertEqual(len(normals), len(group.split()), group)

    def test_every_facelet_is_a_corner_an_edge_or_a_centre(self):
        named = {facelet(name) for group in CORNERS + EDGES for name in group.split()}
        centres = {FACES.index(face) * 9 + 4 for face in FACES}
        self.assertEqual(named | centres, set(range(54)))
        self.assertEqual(len(named), 24 + 24)


class Turns(unittest.TestCase):
    def test_four_of_anything_is_nothing(self):
        for face in FACES:
            self.assertEqual(apply_moves(SOLVED, [face] * 4), SOLVED, face)

    def test_two_of_anything_is_something(self):
        for face in FACES:
            self.assertNotEqual(apply_moves(SOLVED, [face] * 2), SOLVED, face)

    def test_a_quarter_turn_moves_twenty_facelets(self):
        # Eight on the face itself (the centre stays), twelve on the four sides.
        for face in FACES:
            moved = sum(1 for index, source in enumerate(MOVES[face]) if index != source)
            self.assertEqual(moved, 20, face)

    def test_opposite_faces_commute_and_adjacent_ones_do_not(self):
        for a, b in (("U", "D"), ("R", "L"), ("F", "B")):
            self.assertEqual(apply_moves(SOLVED, [a, b]), apply_moves(SOLVED, [b, a]))
        for a, b in (("U", "R"), ("R", "F"), ("F", "U")):
            self.assertNotEqual(apply_moves(SOLVED, [a, b]), apply_moves(SOLVED, [b, a]))

    def test_three_quarter_turns_are_one_the_other_way(self):
        for face in FACES:
            self.assertEqual(
                apply_moves(SOLVED, [face] * 3), apply_move(SOLVED, f"{face}'"), face
            )

    def test_a_double_turn_is_two_quarter_turns(self):
        for face in FACES:
            self.assertEqual(
                apply_moves(SOLVED, [face] * 2), apply_move(SOLVED, f"{face}2"), face
            )

    def test_the_sexy_move_has_order_six(self):
        # (R U R' U') is the most-performed sequence in cubing, and six of them
        # return the cube. Nothing about that survives a wrong sticker.
        state = SOLVED
        for repeat in range(1, 7):
            state = apply_moves(state, parse_moves("R U R' U'"))
            self.assertEqual(state == SOLVED, repeat == 6, f"after {repeat}")

    def test_r_then_u_has_order_one_hundred_and_five(self):
        state, turns = SOLVED, 0
        while True:
            state = apply_moves(state, ["R", "U"])
            turns += 1
            self.assertLess(turns, 200, "R U never came home")
            if state == SOLVED:
                break
        self.assertEqual(turns, 105)

    def test_every_move_is_a_permutation_of_the_solved_colours(self):
        for move in MOVES:
            state = apply_move(SOLVED, move)
            self.assertEqual(sorted(state), sorted(SOLVED), move)

    def test_an_unknown_move_is_refused(self):
        with self.assertRaisesRegex(ValueError, "not a move"):
            apply_move(SOLVED, "M")


class Inverses(unittest.TestCase):
    def test_a_quarter_turn_inverts_to_the_other_quarter(self):
        self.assertEqual(invert("R"), "R'")
        self.assertEqual(invert("R'"), "R")

    def test_a_half_turn_is_its_own_inverse(self):
        self.assertEqual(invert("R2"), "R2")

    def test_every_move_undoes_itself(self):
        for move in MOVES:
            self.assertEqual(apply_moves(SOLVED, [move, invert(move)]), SOLVED, move)


class Notation(unittest.TestCase):
    def test_reads_the_usual_way_of_writing_it(self):
        self.assertEqual(parse_moves("R U R' U'"), ("R", "U", "R'", "U'"))

    def test_commas_and_extra_space_are_fine(self):
        self.assertEqual(parse_moves("  R,U ,  R2 "), ("R", "U", "R2"))

    def test_accepts_the_apostrophes_a_shell_will_let_you_type(self):
        for written in ("R'", "Ri", "R-", "R3", "R’"):
            self.assertEqual(parse_moves(written), ("R'",), written)

    def test_lowercase_faces_are_taken_as_the_face(self):
        self.assertEqual(parse_moves("r u2"), ("R", "U2"))

    def test_nothing_is_a_legal_sequence(self):
        self.assertEqual(parse_moves("   "), ())

    def test_refuses_a_token_it_cannot_read_and_says_which(self):
        for bad in ("X", "U4", "RU", "2R"):
            with self.assertRaisesRegex(ValueError, f'"{bad}" is not a move'):
                parse_moves(bad)


class ReadingAState(unittest.TestCase):
    def test_nothing_and_solved_both_mean_solved(self):
        self.assertEqual(state_from(""), SOLVED)
        self.assertEqual(state_from("  "), SOLVED)
        self.assertEqual(state_from("solved"), SOLVED)
        self.assertEqual(state_from("SOLVED"), SOLVED)

    def test_a_move_sequence_is_applied_to_the_solved_cube(self):
        self.assertEqual(state_from("R U"), apply_moves(SOLVED, ["R", "U"]))

    def test_a_facelet_string_is_taken_as_itself(self):
        scrambled = apply_moves(SOLVED, ["R", "U", "F"])
        self.assertEqual(state_from(scrambled), scrambled)

    def test_a_facelet_string_survives_a_round_trip_through_the_other_form(self):
        state = state_from("R U R' U'")
        self.assertEqual(state_from(state), state)


class Validation(unittest.TestCase):
    def test_the_solved_cube_is_fine(self):
        self.assertEqual(validate(SOLVED), SOLVED)

    def test_the_wrong_length_is_refused(self):
        with self.assertRaisesRegex(ValueError, "54 facelets long"):
            validate(SOLVED[:-1])

    def test_a_colour_that_is_not_a_face_is_refused(self):
        with self.assertRaisesRegex(ValueError, "may only contain"):
            validate("X" + SOLVED[1:])

    def test_the_wrong_number_of_a_colour_is_refused(self):
        with self.assertRaisesRegex(ValueError, "exactly nine times"):
            validate("U" + SOLVED[1:].replace("R", "U", 1))

    def test_something_that_is_not_a_string_at_all_is_refused(self):
        with self.assertRaisesRegex(ValueError, "54 facelets"):
            validate(None)  # type: ignore[arg-type]


class MoveSets(unittest.TestCase):
    def test_each_metric_offers_the_turns_it_promises(self):
        self.assertEqual(generators("U", "quarter"), ("U", "U'"))
        self.assertEqual(generators("U", "half"), ("U", "U2", "U'"))
        self.assertEqual(generators("U", "square"), ("U2",))

    def test_the_whole_cube_has_twelve_quarter_turns_and_eighteen_half(self):
        self.assertEqual(len(generators(FACES, "quarter")), 12)
        self.assertEqual(len(generators(FACES, "half")), 18)

    def test_faces_may_be_written_however_is_convenient(self):
        for written in ("URF", "U R F", "u,r,f", "FUR", "URFU"):
            self.assertEqual(generators(written), generators("URF"), written)

    def test_every_move_set_is_closed_under_inverse(self):
        # The graph relies on this to treat its edges as undirected.
        for metric in ("quarter", "half", "square"):
            moves = generators(FACES, metric)
            self.assertEqual({invert(move) for move in moves}, set(moves), metric)

    def test_an_unknown_face_is_refused_by_name(self):
        with self.assertRaisesRegex(ValueError, "Q is not a face"):
            generators("UQ")

    def test_no_faces_at_all_is_refused(self):
        with self.assertRaisesRegex(ValueError, "at least one face"):
            generators(" ")

    def test_an_unknown_metric_is_refused_with_the_options(self):
        with self.assertRaisesRegex(ValueError, "quarter, half, square"):
            generators(FACES, "wide")


class Net(unittest.TestCase):
    def test_draws_nine_rows_of_the_unfolded_cube(self):
        lines = ascii_net(SOLVED).splitlines()
        self.assertEqual(len(lines), 9)

    def test_the_middle_band_shows_four_faces_and_the_others_one(self):
        lines = [line.split() for line in ascii_net(SOLVED).splitlines()]
        self.assertEqual(lines[0], ["U"] * 3)
        self.assertEqual(lines[4], ["L"] * 3 + ["F"] * 3 + ["R"] * 3 + ["B"] * 3)
        self.assertEqual(lines[8], ["D"] * 3)

    def test_a_turn_shows_up_in_the_net(self):
        # U sends the front's top row to the left face, which is visible on paper.
        lines = [line.split() for line in ascii_net(apply_move(SOLVED, "U")).splitlines()]
        self.assertEqual(lines[3], ["F"] * 3 + ["R"] * 3 + ["B"] * 3 + ["L"] * 3)


if __name__ == "__main__":
    unittest.main()
