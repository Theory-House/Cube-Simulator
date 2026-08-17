"""The CLI shell, driven the way a terminal drives it.

`main` takes an `io` and returns an exit code rather than calling `sys.exit`, which
is what makes this possible: collect output into a buffer, assert on it.

These run against the real boxes in `Blackboxes/`, on purpose -- they're as much a
check that the contract and the boxes still agree as they are a test of the shell.
"""

from __future__ import annotations

import io as _io
import unittest

from blackbox_cli import main
from blackbox_cli.args import parse_action_argv, parse_invocation, suggest
from blackbox_cli.io import Io, strip_ansi, truncate
from blackbox_contract import BlackboxError, action, action_of

CUBE = "rubiks-cube-simulator"


def run(line: str) -> tuple[int, str, str]:
    """Type `line` at the shell. Returns (exit code, stdout, stderr)."""
    out, err = _io.StringIO(), _io.StringIO()
    code = main(line.split() if line else [], Io(out, err, color=False))
    return code, out.getvalue(), err.getvalue()


class Invocations(unittest.TestCase):
    def test_splits_box_action_and_rest(self):
        parsed = parse_invocation(["cube", "apply", "R", "--state", "X"])
        self.assertEqual(parsed.target, "cube")
        self.assertEqual(parsed.verb, "apply")
        self.assertEqual(parsed.rest, ["R", "--state", "X"])

    def test_lifts_global_flags_from_anywhere(self):
        for argv in (["--trace", "cube", "show"], ["cube", "show", "--trace"]):
            parsed = parse_invocation(argv)
            self.assertEqual((parsed.target, parsed.verb), ("cube", "show"), argv)
            self.assertTrue(parsed.wants("trace"), argv)
            self.assertEqual(parsed.rest, [])

    def test_leaves_flags_alone_after_a_double_dash(self):
        parsed = parse_invocation(["cube", "apply", "--", "--trace"])
        self.assertFalse(parsed.wants("trace"))
        self.assertEqual(parsed.rest, ["--", "--trace"])

    def test_extra_positionals_belong_to_the_action(self):
        parsed = parse_invocation(["cube", "apply", "R", "U"])
        self.assertEqual(parsed.rest, ["R", "U"])


class ActionArgv(unittest.TestCase):
    @staticmethod
    def _action():
        @action
        def thing(*rest: str, depth: int = 1, loud: bool = False) -> str:
            """Does it."""
            return "ok"

        return action_of(thing)

    def test_reads_a_value_flag(self):
        args, options = parse_action_argv(["a", "--depth", "4"], self._action())
        self.assertEqual(args, ["a"])
        self.assertEqual(options, {"depth": "4"})

    def test_reads_name_equals_value(self):
        _, options = parse_action_argv(["--depth=4"], self._action())
        self.assertEqual(options, {"depth": "4"})

    def test_a_bool_flag_needs_no_value(self):
        # This is why parsing happens against the declaration: without knowing
        # `loud` is a bool, `--loud a` would eat the positional.
        args, options = parse_action_argv(["--loud", "a"], self._action())
        self.assertEqual(args, ["a"])
        self.assertEqual(options, {"loud": True})

    def test_no_prefix_turns_a_bool_off(self):
        _, options = parse_action_argv(["--no-loud"], self._action())
        self.assertEqual(options, {"loud": False})

    def test_a_missing_value_is_reported(self):
        with self.assertRaisesRegex(BlackboxError, "--depth needs a value"):
            parse_action_argv(["--depth"], self._action())

    def test_an_unknown_flag_suggests_a_real_one(self):
        with self.assertRaisesRegex(BlackboxError, "did you mean --depth"):
            parse_action_argv(["--dpeth", "2"], self._action())

    def test_everything_after_a_double_dash_is_positional(self):
        args, options = parse_action_argv(["--", "--depth"], self._action())
        self.assertEqual(args, ["--depth"])
        self.assertEqual(options, {})


class Suggestions(unittest.TestCase):
    def test_prefers_prefix_then_substring_then_a_near_miss(self):
        self.assertEqual(suggest("scr", ["scramble", "show"]), ["scramble"])
        self.assertEqual(suggest("scrable", ["scramble", "show"]), ["scramble"])
        self.assertEqual(suggest("zzzzzz", ["scramble", "show"]), [])


class Listing(unittest.TestCase):
    def test_no_arguments_lists_the_boxes_with_usage(self):
        code, out, _ = run("")
        self.assertEqual(code, 0)
        self.assertIn("Black boxes", out)
        self.assertIn(CUBE, out)
        self.assertIn("graph-simulator", out)
        self.assertIn("blackbox <box> <action>", out)

    def test_underscore_folders_are_skipped(self):
        _, out, _ = run("list")
        self.assertNotIn("template", out.lower())

    def test_help_explains_the_shell_words(self):
        code, out, _ = run("help")
        self.assertEqual(code, 0)
        self.assertIn("Usage", out)
        self.assertIn("--trace", out)
        self.assertIn("--json", out)


class BoxHelp(unittest.TestCase):
    def test_a_box_lists_its_actions_and_options(self):
        code, out, _ = run(CUBE)
        self.assertEqual(code, 0)
        self.assertIn("Actions", out)
        self.assertIn("scramble", out)
        self.assertIn("--moves <int>", out)
        self.assertIn("(default: 20)", out)

    def test_action_help_separates_arguments_from_options(self):
        code, out, _ = run(f"{CUBE} apply --help")
        self.assertEqual(code, 0)
        self.assertIn("Arguments", out)
        self.assertIn("algorithm", out)
        self.assertIn("Options", out)


class RunningActions(unittest.TestCase):
    def test_runs_one(self):
        code, out, _ = run(f"{CUBE} show")
        self.assertEqual(code, 0)
        self.assertIn("status solved", out)

    def test_options_are_coerced_to_the_declared_type(self):
        _, out, _ = run(f"{CUBE} scramble --moves 12 --seed 99")
        heading = next(line for line in out.splitlines() if line.strip().startswith("scramble "))
        self.assertEqual(len(heading.split()[1:]), 12)

    def test_the_same_seed_gives_the_same_scramble(self):
        _, first, _ = run(f"{CUBE} scramble --moves 8 --seed 5")
        _, again, _ = run(f"{CUBE} scramble --moves 8 --seed 5")
        self.assertEqual(first, again)

    def test_variadic_positionals_arrive_as_typed(self):
        code, out, _ = run(f"{CUBE} invert R U R2")
        self.assertEqual(code, 0)
        self.assertIn("R2 U' R'", out)

    def test_json_prints_data_instead_of_text(self):
        code, out, _ = run(f"{CUBE} invert R U --json")
        self.assertEqual(code, 0)
        self.assertIn('"algorithm"', out)
        self.assertNotIn("status", out)

    def test_other_boxes_work_too(self):
        code, out, _ = run("graph-simulator path a f")
        self.assertEqual(code, 0)
        self.assertIn("a -> c -> f", out)

    def test_an_optional_positional_can_be_omitted(self):
        code, out, _ = run("graph-simulator bfs")
        self.assertEqual(code, 0)
        self.assertIn("from a:", out)

    def test_colour_is_stripped_when_stdout_is_not_a_terminal(self):
        _, out, _ = run(f"{CUBE} show")
        self.assertEqual(out, strip_ansi(out))


class WhenTheUserGetsItWrong(unittest.TestCase):
    def test_an_unknown_box_exits_2_and_suggests_one(self):
        code, _, err = run("rubiks-cube")
        self.assertEqual(code, 2)
        self.assertIn('Unknown black box "rubiks-cube"', err)
        self.assertIn(f"Did you mean {CUBE}", err)

    def test_an_unknown_action_suggests_one(self):
        code, _, err = run(f"{CUBE} scrable")
        self.assertIn("Did you mean scramble", err)
        self.assertIn(code, (1, 2))

    def test_a_bad_value_reports_the_message_and_exits_1(self):
        code, _, err = run(f"{CUBE} apply Q")
        self.assertEqual(code, 1)
        self.assertIn('unknown face "Q"', err)

    def test_a_user_error_is_not_blamed_on_the_box(self):
        _, _, err = run(f"{CUBE} apply Q")
        self.assertNotIn("bug in", err)

    def test_no_traceback_unless_asked(self):
        _, _, plain = run(f"{CUBE} apply Q")
        self.assertNotIn("Traceback", plain)
        _, _, traced = run(f"{CUBE} apply Q --trace")
        self.assertIn("Traceback", traced)

    def test_an_unknown_flag_is_rejected_rather_than_ignored(self):
        code, _, err = run(f"{CUBE} scramble --movs 8")
        self.assertEqual(code, 1)
        self.assertIn('unknown option "--movs"', err)
        self.assertIn("--moves", err)


class Version(unittest.TestCase):
    def test_reports_both_versions(self):
        code, out, _ = run("--version")
        self.assertEqual(code, 0)
        self.assertIn("blackbox", out)
        self.assertIn("contract", out)


class Formatting(unittest.TestCase):
    def test_truncate_adds_an_ellipsis_only_when_it_cuts(self):
        self.assertEqual(truncate("short", 10), "short")
        self.assertTrue(truncate("a much longer string", 10).endswith("…"))
        self.assertEqual(len(truncate("a much longer string", 10)), 10)

    def test_strip_ansi_removes_colour(self):
        self.assertEqual(strip_ansi("\033[31mred\033[0m"), "red")


if __name__ == "__main__":
    unittest.main()
