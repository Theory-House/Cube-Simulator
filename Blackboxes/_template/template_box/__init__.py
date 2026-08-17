"""The core: your actual idea, as plain functions and data.

Rules of the room, and there are only three:

1. No printing, no ``argv``, no files, no HTTP, no front end. Values in, values out.
2. Raise ``ValueError`` (or a subclass) with a message a human can act on. Both
   front ends show it verbatim, so it's user-facing copy.
3. Prefer returning new values over mutating arguments.

The placeholder is the Collatz sequence: halve if even, ``3n+1`` if odd, stop at 1.
Replace it with yours.

    >>> from template_box import collatz
    >>> collatz(6).sequence
    [6, 3, 10, 5, 16, 8, 4, 2, 1]
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CollatzResult:
    start: int
    sequence: list[int]
    """From ``start`` down to 1, inclusive."""

    @property
    def steps(self) -> int:
        return len(self.sequence) - 1

    @property
    def peak(self) -> int:
        return max(self.sequence)


def collatz(start: int, *, max_steps: int = 10_000) -> CollatzResult:
    """Walk the Collatz sequence from ``start`` down to 1.

    :param max_steps: give up rather than hang forever. Any long-running function
        should take a bound like this -- a search that can't be stopped will freeze
        the browser tab it's running in.
    :raises ValueError: if ``start`` isn't a positive integer, or 1 isn't reached
        within ``max_steps``.
    """
    if not isinstance(start, int) or isinstance(start, bool) or start < 1:
        raise ValueError(f"start must be a positive integer (got {start!r})")

    sequence = [start]
    current = start
    while current != 1:
        if len(sequence) > max_steps:
            raise ValueError(f"no 1 within {max_steps} steps from {start} -- raise max_steps")
        current = current // 2 if current % 2 == 0 else 3 * current + 1
        sequence.append(current)

    return CollatzResult(start=start, sequence=sequence)


def longest_under(limit: int) -> CollatzResult:
    """Which start value at or below ``limit`` takes the longest to reach 1.

    :raises ValueError: if ``limit`` isn't a positive integer.
    """
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        raise ValueError(f"limit must be a positive integer (got {limit!r})")

    best = collatz(1)
    for n in range(2, limit + 1):
        candidate = collatz(n)
        if candidate.steps > best.steps:
            best = candidate
    return best


__all__ = ["CollatzResult", "collatz", "longest_under"]
