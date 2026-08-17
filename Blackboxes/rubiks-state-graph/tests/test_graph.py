"""The ball, its edges, and the routes between two states.

The counts asserted here are the published sphere sizes of the cube group, which
makes them a genuine external check rather than a snapshot of whatever the code
happened to produce: **1, 13, 127, 1195** states within 0-3 quarter turns of
solved, and **1, 19, 262, 3502** within 0-3 face turns. If a move table were
wrong these would drift immediately.
"""

from __future__ import annotations

import unittest

from rubiks_state_graph import (
    SOLVED,
    apply_moves,
    ball,
    neighbours,
    shortest_path,
    state_from,
)

BIG = 100_000  # a max_nodes that never gets in the way of a test


class BallSize(unittest.TestCase):
    def test_matches_the_known_quarter_turn_sphere_sizes(self):
        sizes = [len(ball(SOLVED, depth, max_nodes=BIG).nodes) for depth in range(4)]
        self.assertEqual(sizes, [1, 13, 127, 1195])

    def test_matches_the_known_half_turn_sphere_sizes(self):
        sizes = [
            len(ball(SOLVED, depth, metric="half", max_nodes=BIG).nodes) for depth in range(4)
        ]
        self.assertEqual(sizes, [1, 19, 262, 3502])

    def test_the_shells_add_up_to_the_ball(self):
        around = ball(SOLVED, 3, max_nodes=BIG)
        self.assertEqual(sum(around.shells), len(around.nodes))
        self.assertEqual(list(around.shells), [1, 12, 114, 1068])

    def test_depth_zero_is_the_state_on_its_own(self):
        around = ball(SOLVED, 0)
        self.assertEqual(len(around.nodes), 1)
        self.assertEqual(around.edges, ())
        self.assertEqual(around.nodes[0].facelets, SOLVED)

    def test_the_ball_is_the_same_shape_wherever_it_is_centred(self):
        # A Cayley graph looks identical from every node -- a good check that
        # nothing secretly special-cases the solved state.
        from_solved = ball(SOLVED, 2, max_nodes=BIG)
        from_elsewhere = ball(state_from("R U F"), 2, max_nodes=BIG)
        self.assertEqual(len(from_solved.nodes), len(from_elsewhere.nodes))
        self.assertEqual(len(from_solved.edges), len(from_elsewhere.edges))
        self.assertEqual(from_solved.shells, from_elsewhere.shells)


class OneFace(unittest.TestCase):
    """Turning a single face is a four-state world -- small enough to check by hand."""

    def setUp(self):
        self.around = ball(SOLVED, 5, faces="U")

    def test_closes_after_four_states(self):
        self.assertEqual(len(self.around.nodes), 4)
        self.assertTrue(self.around.closed)

    def test_the_shells_stop_where_the_group_does(self):
        # solved, then U and U', then U2. Nothing at distance 3, ever.
        self.assertEqual(self.around.shells, (1, 2, 1))

    def test_it_is_a_four_cycle(self):
        self.assertEqual(len(self.around.edges), 4)
        self.assertEqual(self.around.tree_edges, 3)

    def test_a_ball_that_has_not_closed_says_so(self):
        self.assertFalse(ball(SOLVED, 2, max_nodes=BIG).closed)


class Edges(unittest.TestCase):
    def setUp(self):
        self.around = ball(SOLVED, 3, max_nodes=BIG)

    def test_the_tree_edges_are_a_spanning_tree(self):
        self.assertEqual(self.around.tree_edges, len(self.around.nodes) - 1)

    def test_no_edge_is_listed_twice_and_none_is_a_loop(self):
        pairs = [(edge.source, edge.target) for edge in self.around.edges]
        self.assertEqual(len(set(pairs)), len(pairs))
        self.assertFalse(any(source == target for source, target in pairs))

    def test_every_edge_is_the_move_it_claims_to_be(self):
        for edge in self.around.edges:
            self.assertEqual(
                apply_moves(self.around.nodes[edge.source].facelets, [edge.move]),
                self.around.nodes[edge.target].facelets,
            )

    def test_quarter_turns_make_a_bipartite_graph(self):
        # Every quarter turn flips the parity of the corner permutation, so no
        # two states at the same distance can be one move apart. If a lateral
        # edge ever shows up here, a move table is wrong.
        self.assertEqual(self._lateral(self.around), 0)

    def test_half_turns_do_not(self):
        # A half turn preserves parity, so it can join two states in the same shell.
        self.assertGreater(self._lateral(ball(SOLVED, 2, metric="half", max_nodes=BIG)), 0)

    def test_edges_leaving_the_ball_are_counted_not_drawn(self):
        self.assertGreater(self.around.truncated_edges, 0)
        inside = 2 * len(self.around.edges)
        self.assertEqual(
            inside + self.around.truncated_edges,
            len(self.around.nodes) * len(self.around.moves),
        )

    @staticmethod
    def _lateral(around):
        return sum(
            1
            for edge in around.edges
            if around.nodes[edge.source].depth == around.nodes[edge.target].depth
        )


class Nodes(unittest.TestCase):
    def setUp(self):
        self.around = ball(state_from("R U"), 3, max_nodes=BIG)

    def test_every_path_really_reaches_its_state(self):
        # The single most important check in the file: a node's stored route and
        # its stored state have to agree, or the picture is decorative.
        for node in self.around.nodes:
            self.assertEqual(apply_moves(self.around.origin, node.path), node.facelets)

    def test_depth_is_the_length_of_the_path(self):
        for node in self.around.nodes:
            self.assertEqual(node.depth, len(node.path))

    def test_the_origin_is_node_zero_with_nowhere_to_have_come_from(self):
        origin = self.around.nodes[0]
        self.assertEqual((origin.id, origin.depth, origin.parent, origin.move), (0, 0, None, None))

    def test_a_parent_always_comes_before_its_child(self):
        for node in self.around.nodes[1:]:
            self.assertLess(node.parent, node.id)

    def test_no_state_appears_twice(self):
        states = [node.facelets for node in self.around.nodes]
        self.assertEqual(len(set(states)), len(states))


class Refusals(unittest.TestCase):
    def test_a_ball_too_big_to_draw_says_what_to_do_about_it(self):
        with self.assertRaisesRegex(ValueError, "lower the depth"):
            ball(SOLVED, 5, max_nodes=1000)

    def test_a_negative_depth_is_refused(self):
        with self.assertRaisesRegex(ValueError, "depth must be 0 or more"):
            ball(SOLVED, -1)

    def test_a_useless_budget_is_refused(self):
        with self.assertRaisesRegex(ValueError, "at least 1"):
            ball(SOLVED, 1, max_nodes=0)

    def test_a_bad_move_set_is_refused(self):
        with self.assertRaisesRegex(ValueError, "not a face"):
            ball(SOLVED, 1, faces="UZ")


class Neighbours(unittest.TestCase):
    def test_there_is_one_per_move(self):
        self.assertEqual(len(neighbours(SOLVED)), 12)
        self.assertEqual(len(neighbours(SOLVED, metric="half")), 18)
        self.assertEqual(len(neighbours(SOLVED, faces="UR")), 4)

    def test_they_are_all_different(self):
        states = [state for _, state in neighbours(SOLVED, metric="half")]
        self.assertEqual(len(set(states)), len(states))

    def test_one_move_from_a_turned_cube_gets_you_home(self):
        found = dict(neighbours(state_from("R"), faces="UR"))
        self.assertEqual(found["R'"], SOLVED)


class ShortestPath(unittest.TestCase):
    def test_a_state_is_no_distance_from_itself(self):
        route = shortest_path(SOLVED, SOLVED)
        self.assertEqual(route.distance, 0)
        self.assertEqual(route.moves, ())
        self.assertEqual(route.states, (SOLVED,))

    def test_one_turn_away_is_one_move(self):
        self.assertEqual(shortest_path(SOLVED, state_from("R")).distance, 1)

    def test_three_turns_one_way_is_one_turn_the_other(self):
        route = shortest_path(SOLVED, state_from("R R R"))
        self.assertEqual(route.moves, ("R'",))

    def test_a_sequence_that_undoes_itself_is_no_distance_at_all(self):
        self.assertEqual(shortest_path(SOLVED, state_from("R U U' R'")).distance, 0)

    def test_it_finds_a_route_that_actually_works(self):
        for written in ("R U", "R U R' U'", "F R U' B", "R2 U2"):
            goal = state_from(written)
            route = shortest_path(SOLVED, goal)
            self.assertEqual(apply_moves(SOLVED, route.moves), goal, written)
            self.assertEqual(route.states[0], SOLVED)
            self.assertEqual(route.states[-1], goal)
            self.assertEqual(len(route.states), route.distance + 1)

    def test_it_is_no_longer_than_the_sequence_that_produced_the_state(self):
        for written in ("R U", "R U R' U'", "F R U' B"):
            route = shortest_path(SOLVED, state_from(written))
            self.assertLessEqual(route.distance, len(written.split()), written)

    def test_distance_is_the_same_in_both_directions(self):
        a, b = state_from("R U"), state_from("F' D2")
        self.assertEqual(
            shortest_path(a, b).distance, shortest_path(b, a).distance
        )

    def test_it_works_between_two_states_neither_of_which_is_solved(self):
        a, b = state_from("R U"), state_from("R U F")
        route = shortest_path(a, b)
        self.assertEqual(apply_moves(a, route.moves), b)
        self.assertEqual(route.distance, 1)

    def test_out_of_reach_within_the_budget_says_so(self):
        with self.assertRaisesRegex(ValueError, "raise max-depth"):
            shortest_path(SOLVED, state_from("R U F L D B R U"), max_depth=2)

    def test_a_goal_these_moves_cannot_reach_says_so_differently(self):
        with self.assertRaisesRegex(ValueError, "not connected"):
            shortest_path(SOLVED, state_from("R"), faces="U")

    def test_a_search_that_outgrows_its_budget_gives_up(self):
        with self.assertRaisesRegex(ValueError, "gave up after"):
            shortest_path(SOLVED, state_from("R U F L D B R U"), max_visited=50)

    def test_a_negative_budget_is_refused(self):
        with self.assertRaisesRegex(ValueError, "max-depth must be 0 or more"):
            shortest_path(SOLVED, state_from("R"), max_depth=-1)

    def test_it_searches_far_less_than_the_whole_ball(self):
        # Two balls of radius two beat one of radius four by a wide margin; that
        # margin is the only reason this action can run inside a web request.
        route = shortest_path(SOLVED, state_from("R U R' U'"))
        self.assertEqual(route.distance, 4)
        self.assertLess(route.explored, len(ball(SOLVED, 4, max_nodes=BIG).nodes))


class EveryMetric(unittest.TestCase):
    def test_a_ball_can_be_built_and_walked_in_each_one(self):
        for metric in ("quarter", "half", "square"):
            around = ball(SOLVED, 2, faces="URF", metric=metric)
            self.assertGreater(len(around.nodes), 1, metric)
            for node in around.nodes:
                self.assertEqual(apply_moves(SOLVED, node.path), node.facelets, metric)

    def test_the_squares_subgroup_only_ever_does_half_turns(self):
        around = ball(SOLVED, 2, metric="square")
        self.assertTrue(all(move.endswith("2") for move in around.moves))
        self.assertEqual(len(around.moves), 6)


if __name__ == "__main__":
    unittest.main()
