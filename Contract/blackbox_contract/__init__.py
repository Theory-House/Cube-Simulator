"""The black box contract.

The whole agreement between a black box and the two front ends. Standard library
only -- ``pip install`` nothing.

Neither front end knows what a cube is. No black box knows what argv is. This is
the only thing both sides import, which is why both front ends are cheap to throw
away and rewrite.

A box declares itself like this::

    from blackbox_contract import Result, action, define_blackbox
    from my_thing import solve

    @action
    def solve_it(puzzle, /, *, depth: int = 12) -> Result:
        '''Solve a puzzle.'''
        moves = solve(puzzle, max_depth=depth)
        return Result(data={"moves": moves}, text=" ".join(moves))

    BLACKBOX = define_blackbox(
        id="my-thing",
        name="My Thing",
        description="One sentence.",
        author="your-handle",
        version="0.1.0",
        icon="🧩",
        actions=[solve_it],
    )
"""

from .actions import (
    REQUIRED,
    SUPPORTED_TYPES,
    Action,
    Param,
    Result,
    action,
    action_of,
    as_result,
)
from .discovery import (
    Discovery,
    Failure,
    blackboxes_dir,
    contract_dir,
    discover_blackboxes,
    ensure_importable,
    repo_root,
)
from .errors import BlackboxError, ContractError, is_user_error
from .manifest import CONTRACT_VERSION, RESERVED_IDS, Blackbox, define_blackbox

__all__ = [
    "CONTRACT_VERSION",
    "REQUIRED",
    "RESERVED_IDS",
    "SUPPORTED_TYPES",
    "Action",
    "Blackbox",
    "BlackboxError",
    "ContractError",
    "Discovery",
    "Failure",
    "Param",
    "Result",
    "action",
    "action_of",
    "as_result",
    "blackboxes_dir",
    "contract_dir",
    "define_blackbox",
    "discover_blackboxes",
    "ensure_importable",
    "is_user_error",
    "repo_root",
]
