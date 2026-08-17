"""Tests live next to the box they test and only ever touch the core.

If a test needs to import ``blackbox.py``, that's a hint the logic drifted out of
the core package -- move it back.
"""

from __future__ import annotations

import unittest

from template_box import collatz, longest_under


class Collatz(unittest.TestCase):
    def test_walks_six_down_to_one(self):
        self.assertEqual(collatz(6).sequence, [6, 3, 10, 5, 16, 8, 4, 2, 1])

    def test_counts_steps_and_the_peak(self):
        result = collatz(27)
        self.assertEqual(result.steps, 111)
        self.assertEqual(result.peak, 9232)

    def test_treats_one_as_already_finished(self):
        result = collatz(1)
        self.assertEqual(result.sequence, [1])
        self.assertEqual(result.steps, 0)
        self.assertEqual(result.peak, 1)

    def test_rejects_anything_that_is_not_a_positive_integer(self):
        for bad in (0, -3, 1.5, "6", True):
            with self.assertRaisesRegex(ValueError, "positive integer", msg=repr(bad)):
                collatz(bad)

    def test_gives_up_instead_of_hanging(self):
        with self.assertRaisesRegex(ValueError, "raise max_steps"):
            collatz(27, max_steps=10)


class LongestUnder(unittest.TestCase):
    def test_finds_the_known_record_holder_below_1000(self):
        self.assertEqual(longest_under(1000).start, 871)

    def test_rejects_a_nonsense_limit(self):
        with self.assertRaisesRegex(ValueError, "positive integer"):
            longest_under(0)


if __name__ == "__main__":
    unittest.main()
