"""The layout is arithmetic with a right answer, which is why it lives in Python.

The properties below are the ones the picture depends on: rings that mean
distance, no two states drawn on top of each other, and the same graph drawn the
same way twice.
"""

from __future__ import annotations

import math
import unittest

from rubiks_state_graph import SOLVED, ball, radial, state_from


class Rings(unittest.TestCase):
    def setUp(self):
        self.around = ball(SOLVED, 3, faces="URF")
        self.points = radial(self.around.nodes)

    def test_there_is_a_point_for_every_node(self):
        self.assertEqual(len(self.points), len(self.around.nodes))

    def test_the_selected_state_sits_in_the_middle(self):
        self.assertEqual(self.points[0], (0.0, 0.0))

    def test_distance_from_the_centre_is_distance_in_moves(self):
        span = max(node.depth for node in self.around.nodes)
        for node in self.around.nodes:
            x, y = self.points[node.id]
            self.assertAlmostEqual(math.hypot(x, y), node.depth / span, places=4)

    def test_nothing_is_drawn_outside_the_circle(self):
        for x, y in self.points:
            self.assertLessEqual(math.hypot(x, y), 1.0001)

    def test_no_two_states_land_on_the_same_spot(self):
        self.assertEqual(len(set(self.points)), len(self.points))

    def test_the_same_graph_is_drawn_the_same_way_twice(self):
        self.assertEqual(self.points, radial(ball(SOLVED, 3, faces="URF").nodes))

    def test_siblings_are_neighbours_on_their_ring(self):
        # The point of the wedge rule: a subtree occupies one arc rather than
        # being sprayed around the circle.
        angles = {
            node.id: math.atan2(*reversed(self.points[node.id])) for node in self.around.nodes
        }
        first_ring = sorted(
            (node.id for node in self.around.nodes if node.depth == 1), key=angles.get
        )
        for parent in first_ring:
            children = sorted(
                (node.id for node in self.around.nodes if node.parent == parent),
                key=angles.get,
            )
            arc = angles[children[-1]] - angles[children[0]]
            self.assertLess(arc, 2 * math.pi / len(first_ring), f"subtree of {parent}")


class Awkward(unittest.TestCase):
    def test_a_single_state_does_not_divide_by_zero(self):
        self.assertEqual(radial(ball(SOLVED, 0).nodes), ((0.0, 0.0),))

    def test_a_ball_that_closed_early_still_fills_the_circle(self):
        # faces="U" closes at depth 2 even though depth 5 was asked for, so the
        # rings scale to what was found rather than to what was requested.
        around = ball(SOLVED, 5, faces="U")
        points = radial(around.nodes)
        outermost = max(math.hypot(x, y) for x, y in points)
        self.assertAlmostEqual(outermost, 1.0, places=4)

    def test_laying_out_nothing_is_refused_rather_than_returning_nothing(self):
        with self.assertRaisesRegex(ValueError, "nothing to lay out"):
            radial([])

    def test_it_places_a_ball_centred_anywhere(self):
        around = ball(state_from("R U F"), 2, faces="UR")
        points = radial(around.nodes)
        self.assertEqual(points[0], (0.0, 0.0))
        self.assertEqual(len(set(points)), len(points))


if __name__ == "__main__":
    unittest.main()
