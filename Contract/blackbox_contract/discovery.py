"""Finding black boxes on disk.

There is deliberately no central registry file to edit: we scan ``Blackboxes/*``
for a ``blackbox.py`` and import it. Ten people can add ten boxes in ten branches
and none of them will conflict on merge.

A broken box is reported, never fatal -- one person's half-finished branch should
not take the dashboard down for everybody else.
"""

from __future__ import annotations

import importlib.util
import os
import sys
import traceback
from dataclasses import dataclass, field
from pathlib import Path

from .manifest import Blackbox

#: Directories starting with these are scaffolding (like ``_template``), not boxes.
_IGNORED_PREFIXES = ("_", ".")

#: The module-level name a ``blackbox.py`` must bind its manifest to.
MANIFEST_ATTRIBUTE = "BLACKBOX"


@dataclass(frozen=True, slots=True)
class Failure:
    """A directory that looked like a box but would not load."""

    directory: str
    message: str
    traceback: str = ""


@dataclass(frozen=True, slots=True)
class Discovery:
    blackboxes: list[Blackbox] = field(default_factory=list)
    failures: list[Failure] = field(default_factory=list)

    def find(self, box_id: str) -> Blackbox | None:
        return next((box for box in self.blackboxes if box.id == box_id), None)

    @property
    def ids(self) -> list[str]:
        return [box.id for box in self.blackboxes]


def repo_root() -> Path:
    """This file is ``<root>/Contract/blackbox_contract/discovery.py``."""
    return Path(__file__).resolve().parents[2]


def contract_dir() -> Path:
    return repo_root() / "Contract"


def blackboxes_dir() -> Path:
    """Where the boxes live.

    Override with ``BLACKBOX_DIR`` if you want the front ends pointed at a scratch
    pile somewhere else.
    """
    override = os.environ.get("BLACKBOX_DIR")
    return Path(override).expanduser().resolve() if override else repo_root() / "Blackboxes"


def ensure_importable(*directories: Path) -> None:
    """Put directories on ``sys.path`` so their packages can be imported.

    This is what lets a box be used straight from a clone, with no ``pip install``
    and no virtualenv. The cost is that top-level package names are shared across
    the repo, so two boxes must not both ship a package called ``cube``.
    """
    for directory in directories:
        entry = str(directory)
        if entry not in sys.path:
            sys.path.insert(0, entry)


def discover_blackboxes(directory: Path | None = None) -> Discovery:
    """Import every black box under ``directory``.

    Returns both the boxes that loaded and the ones that didn't. Never raises for
    a bad box.
    """
    root = directory or blackboxes_dir()
    discovery = Discovery()

    if not root.is_dir():
        return discovery

    ensure_importable(contract_dir())

    for candidate in sorted(p for p in root.iterdir() if p.is_dir()):
        if candidate.name.startswith(_IGNORED_PREFIXES):
            continue

        entry_point = candidate / "blackbox.py"
        if not entry_point.is_file():
            # Not a box yet. Quiet on purpose -- work in progress is fine.
            continue

        try:
            manifest = _load_manifest(candidate, entry_point)
        except Exception as error:  # noqa: BLE001 -- a box may fail any way it likes
            discovery.failures.append(
                Failure(
                    directory=candidate.name,
                    message=f"{type(error).__name__}: {error}",
                    traceback=traceback.format_exc(),
                )
            )
            continue

        clash = discovery.find(manifest.id)
        if clash is not None:
            discovery.failures.append(
                Failure(
                    directory=candidate.name,
                    message=(
                        f"id {manifest.id!r} is already claimed by "
                        f"{clash.directory.name if clash.directory else 'another box'}"
                    ),
                )
            )
            continue

        if manifest.id != candidate.name:
            discovery.failures.append(
                Failure(
                    directory=candidate.name,
                    message=f"id {manifest.id!r} does not match its folder name",
                )
            )
            continue

        discovery.blackboxes.append(manifest)

    discovery.blackboxes.sort(key=lambda box: box.name.lower())
    return discovery


def _load_manifest(directory: Path, entry_point: Path) -> Blackbox:
    # The box's own directory goes on sys.path first, so `from rubiks_cube import
    # Cube` works inside blackbox.py without anything being installed.
    ensure_importable(directory)

    module_name = f"_blackbox_{directory.name.replace('-', '_')}"
    spec = importlib.util.spec_from_file_location(module_name, entry_point)
    if spec is None or spec.loader is None:
        raise ImportError(f"could not load {entry_point}")

    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(module_name, None)
        raise

    manifest = getattr(module, MANIFEST_ATTRIBUTE, None)
    if manifest is None:
        raise AttributeError(
            f"blackbox.py defines no {MANIFEST_ATTRIBUTE} "
            f"(expected `{MANIFEST_ATTRIBUTE} = define_blackbox(...)`)"
        )
    if not isinstance(manifest, Blackbox):
        raise TypeError(f"{MANIFEST_ATTRIBUTE} must come from define_blackbox()")

    return manifest.located_at(directory)
