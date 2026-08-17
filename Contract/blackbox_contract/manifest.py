"""The manifest: the only thing the CLI and the dashboard read directly."""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from .actions import Action, action_of
from .errors import ContractError

#: Bump the minor when adding an optional field, the major when breaking one.
CONTRACT_VERSION = "2.0.0"

#: Names the CLI claims for itself, so no box may use them as an id.
RESERVED_IDS = frozenset({"list", "help", "boxes", "test"})

_ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_SEMVER = re.compile(r"^\d+\.\d+\.\d+([-.0-9A-Za-z]+)?$")


@dataclass(frozen=True, slots=True)
class Blackbox:
    """One self-contained toy, model, or solver."""

    id: str
    """kebab-case, unique, stable. Also the name people type in the terminal."""

    name: str
    description: str
    author: str
    version: str
    actions: tuple[Action, ...]
    icon: str = "◇"
    tags: tuple[str, ...] = ()
    directory: Path | None = None
    """Filled in by discovery; ``None`` when the box was built by hand in a test."""

    def find(self, name: str) -> Action | None:
        """Look an action up by its kebab-case name."""
        return next((a for a in self.actions if a.name == name), None)

    def located_at(self, directory: Path) -> Blackbox:
        """A copy that knows where it was loaded from."""
        return replace(self, directory=directory)

    def to_json(self) -> dict[str, Any]:
        """Everything the dashboard needs to draw a sidebar entry and a panel."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "author": self.author,
            "version": self.version,
            "icon": self.icon,
            "tags": list(self.tags),
            "contractVersion": CONTRACT_VERSION,
            "actions": [action.to_json() for action in self.actions],
        }


def define_blackbox(
    *,
    id: str,
    name: str,
    description: str,
    author: str,
    version: str,
    actions: Sequence[Any],
    icon: str = "◇",
    tags: Iterable[str] = (),
) -> Blackbox:
    """Declare a black box.

    Validates eagerly, so a typo shows up when the module is imported rather than
    halfway through a demo.

    ``actions`` is a list of functions decorated with :func:`~blackbox_contract.action`.

    :raises ContractError: listing everything that's wrong, not just the first thing.
    """
    problems: list[str] = []

    for label, value in (
        ("id", id),
        ("name", name),
        ("description", description),
        ("author", author),
        ("version", version),
    ):
        if not isinstance(value, str) or not value.strip():
            problems.append(f"{label!r} is required and must be a non-empty string")

    if isinstance(id, str) and id and not _ID.match(id):
        problems.append(f"'id' must be kebab-case (got {id!r})")
    if isinstance(id, str) and id in RESERVED_IDS:
        problems.append(f"'id' {id!r} is reserved by the CLI -- pick another")
    if isinstance(version, str) and version and not _SEMVER.match(version):
        problems.append(f"'version' must look like semver (got {version!r})")

    resolved: list[Action] = []
    if not actions:
        problems.append("'actions' is empty -- a box with no actions cannot be run")
    else:
        try:
            resolved = [action_of(target) for target in actions]
        except ContractError as error:
            problems.append(str(error))

    seen: set[str] = set()
    for candidate in resolved:
        if candidate.name in seen:
            problems.append(f"two actions are both called {candidate.name!r}")
        seen.add(candidate.name)

    tags = tuple(tags)
    if not all(isinstance(tag, str) for tag in tags):
        problems.append("'tags' must be strings")

    if problems:
        listed = "\n".join(f"  - {problem}" for problem in problems)
        raise ContractError(f"invalid black box manifest for {id!r}:\n{listed}")

    return Blackbox(
        id=id,
        name=name,
        description=description,
        author=author,
        version=version,
        actions=tuple(resolved),
        icon=icon,
        tags=tags,
    )
