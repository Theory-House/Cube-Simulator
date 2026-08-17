"""Errors whose messages are meant for a human."""

from __future__ import annotations


class BlackboxError(Exception):
    """A problem the user can act on.

    Both front ends print ``str(error)`` verbatim and nothing else -- no stack
    trace, no traceback -- so treat the message as user-facing copy. Name the
    offending value and say what was expected:

        raise BlackboxError(f'unknown face "{token}" (expected one of U R F D L B)')

    ``ValueError`` counts as one of these too -- see :func:`is_user_error`. That's
    what lets a core stay free of any dependency on this package and still produce
    good messages: raise a plain ``ValueError`` (or your own subclass of it) and
    both front ends will show it properly.

    Anything else is treated as a bug in the box: still reported, but with a nudge
    to re-run with ``--trace``.
    """


class ContractError(Exception):
    """A black box declared itself wrongly.

    Raised at import time -- a typo in a manifest should surface when the box is
    loaded, not halfway through somebody's demo.
    """


def is_user_error(error: BaseException) -> bool:
    """Should this be shown as a one-line message rather than a stack trace?

    True for :class:`BlackboxError` and for any ``ValueError``, which is Python's
    conventional "you gave me a bad value". Both front ends ask this question, so
    they agree on the answer.
    """
    return isinstance(error, (BlackboxError, ValueError))
