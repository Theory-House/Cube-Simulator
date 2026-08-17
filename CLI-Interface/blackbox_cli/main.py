"""The CLI shell: discover black boxes, print lists, dispatch to an action.

Everything here is routing and presentation. The shell knows nothing about cubes or
graphs, and a black box knows nothing about argv -- the contract is the whole
conversation between them.

``main`` returns an exit code instead of calling ``sys.exit``, so a test can drive
it directly:

===  ==========================================
0    fine
1    the action failed
2    the user typed something that isn't a thing
===  ==========================================
"""

from __future__ import annotations

import traceback
from collections.abc import Sequence

from blackbox_contract import (
    CONTRACT_VERSION,
    Blackbox,
    discover_blackboxes,
    is_user_error,
)

from . import testing
from .args import parse_action_argv, parse_invocation, suggest
from .io import Io
from .render import print_action_help, print_box, print_help, print_list, print_result

CLI_VERSION = "0.2.0"


def main(argv: Sequence[str] | None = None, io: Io | None = None) -> int:
    invocation = parse_invocation(list(argv or []))
    if io is None:
        io = Io(color=False if invocation.wants("no_color") else None)

    if invocation.wants("version"):
        io.log(f"blackbox {CLI_VERSION} (contract {CONTRACT_VERSION})")
        return 0

    # `test` needs no discovery -- it runs suites in subprocesses.
    if invocation.target == "test":
        return testing.run(io, invocation.verb, verbose=invocation.wants("trace"))

    discovery = discover_blackboxes()
    for failure in discovery.failures:
        io.warn(f"  ! Blackboxes/{failure.directory} did not load: {failure.message}")
        if invocation.wants("trace") and failure.traceback:
            io.warn(failure.traceback)

    if invocation.target is None:
        if invocation.wants("help"):
            print_help(io, discovery.blackboxes)
        else:
            print_list(io, discovery.blackboxes, with_usage=True)
        return 0

    if invocation.target == "help":
        print_help(io, discovery.blackboxes)
        return 0

    if invocation.target in ("list", "boxes"):
        print_list(io, discovery.blackboxes, with_usage=False)
        return 0

    box = discovery.find(invocation.target)
    if box is None:
        return _unknown_box(io, invocation.target, discovery.ids)

    if invocation.verb is None:
        print_box(io, box)
        return 0

    action = box.find(invocation.verb)
    if action is None:
        return _unknown_action(io, box, invocation.verb)

    if invocation.wants("help"):
        print_action_help(io, box, action)
        return 0

    try:
        args, options = parse_action_argv(invocation.rest, action)
        result = action.call(args, options)
    except Exception as error:  # noqa: BLE001 -- a box may fail any way it likes
        return _report(io, box, error, trace=invocation.wants("trace"))

    print_result(io, result, as_json=invocation.wants("json"))
    return 0


def _unknown_box(io: Io, target: str, known: list[str]) -> int:
    io.error(f'  Unknown black box "{target}".')
    guesses = suggest(target, known)
    if guesses:
        io.error(f"  Did you mean {', '.join(guesses)}?")
    io.error('  Run "blackbox list" to see them all.')
    return 2


def _unknown_action(io: Io, box: Blackbox, verb: str) -> int:
    io.error(f'  "{box.id}" has no action "{verb}".')
    guesses = suggest(verb, [action.name for action in box.actions])
    if guesses:
        io.error(f"  Did you mean {', '.join(guesses)}?")
    io.error(f'  Run "blackbox {box.id}" to see its actions.')
    return 1 if guesses else 2


def _report(io: Io, box: Blackbox, error: BaseException, *, trace: bool) -> int:
    """User errors get one line. Anything else is a bug in the box, and says so."""
    io.error(f"  {error}" if str(error) else f"  {type(error).__name__}")

    if not is_user_error(error):
        io.error(
            f"  (that looks like a bug in {box.id} rather than something you typed"
            f"{'' if trace else ' -- re-run with --trace for the traceback'})"
        )
    if trace:
        io.error("".join(traceback.format_exception(error)).rstrip())
    return 1
