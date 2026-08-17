"""Argument parsing.

Two phases, because the second one can be exact.

**Phase one** pulls out the global flags and the ``<box> <action>`` pair at the
front, without knowing anything about the box.

**Phase two** parses the rest *against the action's declared parameters*, so we
always know whether ``--full`` takes a value or is a switch. That's what avoids the
classic ``--full 27`` ambiguity, and it means an unknown flag can be rejected with
a suggestion instead of being silently ignored -- a silently-dropped ``--movs 8``
is a genuinely awful way to lose half an hour.

Long flags only, deliberately. Auto-derived short aliases would silently change
meaning the day somebody adds another option to the same action.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from blackbox_contract import Action, BlackboxError, Param

#: Global switches the shell handles itself. All boolean, so phase one can consume
#: them without knowing anything else.
GLOBAL_FLAGS: dict[str, str] = {
    "--help": "help",
    "-h": "help",
    "--trace": "trace",
    "--json": "json",
    "--no-color": "no_color",
    "--version": "version",
}


@dataclass(slots=True)
class Invocation:
    """What phase one worked out."""

    target: str | None = None
    """The box id, or a shell word like ``list``."""

    verb: str | None = None
    """The action name."""

    rest: list[str] = field(default_factory=list)
    """Everything left for phase two."""

    globals: dict[str, bool] = field(default_factory=dict)

    def wants(self, name: str) -> bool:
        return bool(self.globals.get(name))


def parse_invocation(argv: Sequence[str]) -> Invocation:
    """Phase one: global flags, then up to two positional words.

    Global flags are lifted out wherever they appear -- ``blackbox --trace cube show``
    and ``blackbox cube show --trace`` are the same command. Everything after a bare
    ``--`` is left alone, so an action can still receive a literal ``--trace``.
    """
    invocation = Invocation()

    remaining: list[str] = []
    seen_separator = False
    for token in argv:
        if seen_separator:
            remaining.append(token)
            continue
        if token == "--":
            seen_separator = True
            remaining.append(token)
            continue
        if token in GLOBAL_FLAGS:
            invocation.globals[GLOBAL_FLAGS[token]] = True
            continue
        remaining.append(token)

    positionals: list[str] = []
    index = 0
    while index < len(remaining):
        token = remaining[index]
        if token.startswith("-") and token != "-":
            break  # an action flag; everything from here is phase two's problem
        if len(positionals) == 2:
            break  # extra positionals belong to the action
        positionals.append(token)
        index += 1

    invocation.rest = remaining[index:]
    if positionals:
        invocation.target = positionals[0]
    if len(positionals) > 1:
        invocation.verb = positionals[1]
    return invocation


def parse_action_argv(tokens: Sequence[str], action: Action) -> tuple[list[str], dict[str, object]]:
    """Phase two: parse the remainder against ``action``'s declared parameters.

    :returns: positional arguments, and options keyed by their Python names.
    :raises BlackboxError: on an unknown or malformed flag.
    """
    by_flag: dict[str, Param] = {param.cli_name: param for param in action.options}
    args: list[str] = []
    options: dict[str, object] = {}
    positional_only = False

    index = 0
    while index < len(tokens):
        token = tokens[index]
        index += 1

        if positional_only:
            args.append(token)
            continue
        if token == "--":
            positional_only = True
            continue
        if not token.startswith("--"):
            args.append(token)
            continue

        body = token[2:]

        if "=" in body:
            name, value = body.split("=", 1)
            options[_resolve(name, by_flag, action).name] = value
            continue

        if body.startswith("no-") and body[3:] in by_flag and by_flag[body[3:]].type is bool:
            options[by_flag[body[3:]].name] = False
            continue

        param = _resolve(body, by_flag, action)
        if param.type is bool:
            options[param.name] = True
            continue

        if index >= len(tokens):
            raise BlackboxError(f'--{param.cli_name} needs a value')
        options[param.name] = tokens[index]
        index += 1

    return args, options


def _resolve(name: str, by_flag: dict[str, Param], action: Action) -> Param:
    param = by_flag.get(name)
    if param is not None:
        return param

    message = f'unknown option "--{name}"'
    guesses = suggest(name, list(by_flag))
    if guesses:
        message += f" -- did you mean {', '.join('--' + guess for guess in guesses)}?"
    elif by_flag:
        message += f" ({action.name} takes {', '.join('--' + flag for flag in by_flag)})"
    else:
        message += f" ({action.name} takes no options)"
    raise BlackboxError(message)


def suggest(needle: str, candidates: Iterable[str], limit: int = 3) -> list[str]:
    """Cheap "did you mean" -- prefix, then substring, then a one-or-two-typo edit
    distance. Good enough to catch ``scrable`` and not clever enough to be annoying.
    """
    wanted = needle.lower()
    scored: list[tuple[int, str]] = []

    for candidate in candidates:
        name = candidate.lower()
        if name.startswith(wanted):
            scored.append((0, candidate))
        elif wanted in name:
            scored.append((1, candidate))
        else:
            distance = _edit_distance(wanted, name)
            if distance <= 2:
                scored.append((2 + distance, candidate))

    scored.sort(key=lambda pair: (pair[0], pair[1]))
    return [candidate for _, candidate in scored[:limit]]


def _edit_distance(a: str, b: str) -> int:
    """Standard Levenshtein, single row."""
    previous = list(range(len(b) + 1))
    for i, left in enumerate(a, start=1):
        current = [i]
        for j, right in enumerate(b, start=1):
            current.append(
                min(
                    previous[j] + 1,
                    current[j - 1] + 1,
                    previous[j - 1] + (0 if left == right else 1),
                )
            )
        previous = current
    return previous[len(b)]
