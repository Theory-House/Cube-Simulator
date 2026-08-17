"""The plug: metadata plus actions, and nothing else.

``id`` must match the folder name. Keep this file free of heavy imports and side
effects -- the dashboard imports every manifest up front to build the sidebar.

Notice there is no CLI code and no React code here. You declare functions; the two
front ends decide how to present them. The CLI turns each action into a command
with flags, and the dashboard builds a form from the same declaration -- which is
why a Python-only box still gets a working GUI tab.
"""

from __future__ import annotations

from blackbox_contract import Result, action, define_blackbox
from template_box import collatz, longest_under


@action(help={"full": "print every term instead of a summary"})
def run(start: int = 27, /, *, full: bool = False) -> Result:
    """Walk the Collatz sequence from a starting number."""
    # `/` keeps `start` positional even though it has a default, so this reads
    # `run 27` rather than `run --start 27`.
    result = collatz(start)

    summary = f"  {result.start} reaches 1 in {result.steps} steps, peaking at {result.peak}"
    text = summary
    if full:
        text += "\n\n  " + " -> ".join(str(value) for value in result.sequence)

    return Result(
        data={
            "start": result.start,
            "sequence": result.sequence,
            "steps": result.steps,
            "peak": result.peak,
        },
        text=text,
    )


@action(help={"limit": "upper bound to search"})
def longest(*, limit: int = 1000) -> Result:
    """Find the longest sequence below a limit."""
    result = longest_under(limit)
    return Result(
        data={"limit": limit, "start": result.start, "steps": result.steps},
        text=f"  under {limit}: {result.start} wins with {result.steps} steps",
    )


BLACKBOX = define_blackbox(
    id="template",
    name="Template",
    description="Copy this folder to start a new black box. Currently: a Collatz toy.",
    author="your-github-handle",
    version="0.1.0",
    icon="📦",
    tags=["template"],
    actions=[run, longest],
)
