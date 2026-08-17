"""The contract's introspection is the load-bearing part of the whole repo: get it
wrong and every box's CLI flags and every dashboard form are wrong together. So these
tests pin down exactly how a signature turns into parameters.
"""

from __future__ import annotations

import unittest

from blackbox_contract import (
    BlackboxError,
    ContractError,
    Result,
    action,
    action_of,
    as_result,
    define_blackbox,
    is_user_error,
)


def spec(func):
    """The Action derived from a decorated function."""
    return action_of(func)


class NamesAndDescriptions(unittest.TestCase):
    def test_name_comes_from_the_function_with_underscores_hyphenated(self):
        @action
        def do_a_thing() -> str:
            """Does a thing."""
            return "done"

        self.assertEqual(spec(do_a_thing).name, "do-a-thing")

    def test_name_can_be_overridden(self):
        @action(name="apply")
        def apply_algorithm() -> str:
            """Applies it."""
            return "ok"

        self.assertEqual(spec(apply_algorithm).name, "apply")

    def test_description_is_the_first_docstring_line(self):
        @action
        def thing() -> str:
            """The short version.

            The long version, which help output does not show.
            """
            return "ok"

        self.assertEqual(spec(thing).description, "The short version.")

    def test_a_missing_docstring_is_refused(self):
        with self.assertRaisesRegex(ContractError, "needs a docstring"):

            @action
            def undocumented() -> str:
                return "ok"


class ParameterKinds(unittest.TestCase):
    """Required things are positional, optional things are flags, and `/` or `*`
    override that."""

    def test_a_parameter_without_a_default_is_positional(self):
        @action
        def thing(subject: str) -> str:
            """Does it."""
            return subject

        param = spec(thing).params[0]
        self.assertTrue(param.positional)
        self.assertTrue(param.required)

    def test_a_parameter_with_a_default_becomes_a_flag(self):
        @action
        def thing(depth: int = 3) -> str:
            """Does it."""
            return str(depth)

        param = spec(thing).params[0]
        self.assertFalse(param.positional)
        self.assertEqual(param.default, 3)

    def test_slash_keeps_a_defaulted_parameter_positional(self):
        @action
        def thing(start: int = 27, /) -> str:
            """Does it."""
            return str(start)

        param = spec(thing).params[0]
        self.assertTrue(param.positional)
        self.assertFalse(param.required)

    def test_star_forces_a_required_parameter_to_be_a_flag(self):
        @action
        def thing(*, target: str) -> str:
            """Does it."""
            return target

        param = spec(thing).params[0]
        self.assertFalse(param.positional)
        self.assertTrue(param.required)

    def test_var_positional_is_variadic(self):
        @action
        def thing(*tokens: str) -> str:
            """Does it."""
            return " ".join(tokens)

        param = spec(thing).params[0]
        self.assertTrue(param.positional)
        self.assertTrue(param.variadic)
        self.assertFalse(param.required)

    def test_usage_string_marks_required_and_variadic(self):
        @action
        def thing(subject: str, extra: str = "", /, *rest: str) -> str:
            """Does it."""
            return subject

        self.assertEqual(spec(thing).usage, "<subject> [extra] [rest...]")


class Annotations(unittest.TestCase):
    def test_optional_annotation_allows_none(self):
        @action
        def thing(*, seed: int | None = None) -> str:
            """Does it."""
            return str(seed)

        param = spec(thing).params[0]
        self.assertIs(param.type, int)
        self.assertTrue(param.optional)
        self.assertIsNone(param.coerce(None))

    def test_an_unannotated_parameter_is_a_string(self):
        @action
        def thing(subject) -> str:
            """Does it."""
            return subject

        self.assertIs(spec(thing).params[0].type, str)

    def test_unsupported_annotations_are_refused_at_import(self):
        with self.assertRaisesRegex(ContractError, "may only take"):

            @action
            def thing(*, values: list[int] = []) -> str:
                """Does it."""
                return ""

    def test_kwargs_is_refused(self):
        with self.assertRaisesRegex(ContractError, "may not take"):

            @action
            def thing(**anything) -> str:
                """Does it."""
                return ""

    def test_a_variadic_after_a_flag_is_refused(self):
        # There would be no way to pass the variadic without also passing `depth`.
        with self.assertRaisesRegex(ContractError, "put the variadic first"):

            @action
            def thing(depth: int = 1, *rest: str) -> str:
                """Does it."""
                return ""


@action
def _coercible(*, count: int = 0, ratio: float = 0.0, loud: bool = False, label: str = "x") -> str:
    """One of each supported type, for the coercion tests."""
    return f"{count} {ratio} {loud} {label}"


class Coercion(unittest.TestCase):
    @staticmethod
    def _param(name):
        return next(param for param in spec(_coercible).params if param.name == name)

    def test_strings_become_numbers(self):
        self.assertEqual(self._param("count").coerce("42"), 42)
        self.assertEqual(self._param("count").coerce(42), 42)
        self.assertEqual(self._param("ratio").coerce("1.5"), 1.5)

    def test_a_bad_number_names_the_flag(self):
        with self.assertRaisesRegex(BlackboxError, r"--count expects an integer"):
            self._param("count").coerce("banana")

    def test_a_flag_where_a_number_belongs_is_refused(self):
        with self.assertRaisesRegex(BlackboxError, "expects a number, not a flag"):
            self._param("count").coerce(True)

    def test_bools_accept_the_usual_spellings(self):
        param = self._param("loud")
        for truthy in ("true", "1", "yes", "on", True):
            self.assertIs(param.coerce(truthy), True, repr(truthy))
        for falsy in ("false", "0", "no", "off", False):
            self.assertIs(param.coerce(falsy), False, repr(falsy))

    def test_a_bad_bool_names_the_flag(self):
        with self.assertRaisesRegex(BlackboxError, "--loud expects true or false"):
            self._param("loud").coerce("perhaps")

    def test_none_is_refused_when_not_optional(self):
        with self.assertRaisesRegex(BlackboxError, "may not be empty"):
            self._param("label").coerce(None)


class Calling(unittest.TestCase):
    @staticmethod
    def sample():
        @action
        def thing(subject: str, /, *rest: str, depth: int = 2, loud: bool = False) -> Result:
            """Does it."""
            return Result(data={"subject": subject, "rest": list(rest), "depth": depth, "loud": loud})

        return spec(thing)

    def test_binds_positionals_variadic_and_options(self):
        result = self.sample().call(["a", "b", "c"], {"depth": "5", "loud": "true"})
        self.assertEqual(result.data, {"subject": "a", "rest": ["b", "c"], "depth": 5, "loud": True})

    def test_defaults_apply_when_options_are_absent(self):
        self.assertEqual(self.sample().call(["a"]).data["depth"], 2)

    def test_a_missing_required_argument_is_named(self):
        with self.assertRaisesRegex(BlackboxError, "missing argument <subject>"):
            self.sample().call([])

    def test_an_unknown_option_is_rejected_not_ignored(self):
        # The whole point: a silently-dropped --dpeth is how you lose half an hour.
        with self.assertRaisesRegex(BlackboxError, 'unknown option "--dpeth"'):
            self.sample().call(["a"], {"dpeth": 3})

    def test_extra_positionals_are_rejected_when_there_is_no_variadic(self):
        @action
        def thing(subject: str) -> str:
            """Does it."""
            return subject

        with self.assertRaisesRegex(BlackboxError, "unexpected extra argument"):
            spec(thing).call(["a", "b"])


class Results(unittest.TestCase):
    def test_a_result_passes_through(self):
        original = Result(data={"a": 1}, text="a=1")
        self.assertIs(as_result(original), original)

    def test_a_string_becomes_both_data_and_text(self):
        converted = as_result("hello")
        self.assertEqual(converted.data, "hello")
        self.assertEqual(converted.text, "hello")

    def test_anything_else_becomes_data_with_no_text(self):
        converted = as_result({"a": 1})
        self.assertEqual(converted.data, {"a": 1})
        self.assertIsNone(converted.text)

    def test_an_action_may_return_a_bare_value(self):
        @action
        def thing() -> dict:
            """Does it."""
            return {"a": 1}

        self.assertEqual(spec(thing).call().data, {"a": 1})


class UserErrors(unittest.TestCase):
    def test_blackbox_errors_and_value_errors_are_user_facing(self):
        self.assertTrue(is_user_error(BlackboxError("nope")))
        self.assertTrue(is_user_error(ValueError("nope")))

    def test_a_value_error_subclass_counts_too(self):
        # This is what lets a core raise its own error type without importing the
        # contract at all.
        class MyCoreError(ValueError):
            pass

        self.assertTrue(is_user_error(MyCoreError("nope")))

    def test_everything_else_is_a_bug(self):
        for bug in (TypeError("nope"), RuntimeError("nope"), KeyError("nope")):
            self.assertFalse(is_user_error(bug), repr(bug))


class Manifests(unittest.TestCase):
    @staticmethod
    def _action():
        @action
        def thing() -> str:
            """Does it."""
            return "ok"

        return thing

    def _define(self, **overrides):
        defaults = dict(
            id="a-box",
            name="A Box",
            description="One sentence.",
            author="someone",
            version="0.1.0",
            actions=[self._action()],
        )
        return define_blackbox(**{**defaults, **overrides})

    def test_a_valid_manifest_round_trips_to_json(self):
        payload = self._define(icon="🧩", tags=["toy"]).to_json()
        self.assertEqual(payload["id"], "a-box")
        self.assertEqual(payload["tags"], ["toy"])
        self.assertEqual(payload["actions"][0]["name"], "thing")

    def test_ids_must_be_kebab_case(self):
        with self.assertRaisesRegex(ContractError, "kebab-case"):
            self._define(id="A_Box")

    def test_reserved_ids_are_refused(self):
        for reserved in ("list", "help", "boxes", "test"):
            with self.assertRaisesRegex(ContractError, "reserved"):
                self._define(id=reserved)

    def test_versions_must_look_like_semver(self):
        with self.assertRaisesRegex(ContractError, "semver"):
            self._define(version="one")

    def test_a_box_needs_at_least_one_action(self):
        with self.assertRaisesRegex(ContractError, "actions' is empty"):
            self._define(actions=[])

    def test_an_undecorated_function_is_refused(self):
        def plain():
            """Not decorated."""

        with self.assertRaisesRegex(ContractError, "no @action decorator"):
            self._define(actions=[plain])

    def test_duplicate_action_names_are_refused(self):
        with self.assertRaisesRegex(ContractError, "both called"):
            self._define(actions=[self._action(), self._action()])

    def test_every_problem_is_reported_at_once(self):
        with self.assertRaises(ContractError) as caught:
            self._define(id="Bad Id", version="nope")
        self.assertIn("kebab-case", str(caught.exception))
        self.assertIn("semver", str(caught.exception))

    def test_find_looks_an_action_up_by_name(self):
        box = self._define()
        self.assertIsNotNone(box.find("thing"))
        self.assertIsNone(box.find("missing"))


if __name__ == "__main__":
    unittest.main()
