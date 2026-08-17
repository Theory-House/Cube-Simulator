"""``blackbox test`` -- run every suite in the repo.

Each suite runs in its own subprocess with its own directory as the top of the
import path. That's not paranoia: two boxes both shipping a ``tests`` package would
collide in a single interpreter, and one box's import-time explosion shouldn't take
the whole run down.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from blackbox_contract import blackboxes_dir, contract_dir, repo_root

from .args import suggest
from .io import Io, pad_end

_RAN = re.compile(r"^Ran (\d+) test", re.MULTILINE)


@dataclass(frozen=True, slots=True)
class Suite:
    label: str
    directory: Path


def find_suites(only: str | None = None) -> list[Suite]:
    """Every directory with a ``tests/`` folder: the shared code, then the boxes.

    ``_template`` is included even though the front ends skip it -- a template that
    has quietly stopped working is worse than no template.
    """
    suites: list[Suite] = []

    for label, directory in (
        ("Contract", contract_dir()),
        ("CLI-Interface", repo_root() / "CLI-Interface"),
        ("bridge", repo_root() / "GUI-Interface" / "bridge"),
    ):
        if (directory / "tests").is_dir():
            suites.append(Suite(label=label, directory=directory))

    boxes = blackboxes_dir()
    if boxes.is_dir():
        for candidate in sorted(p for p in boxes.iterdir() if p.is_dir()):
            if (candidate / "tests").is_dir():
                suites.append(Suite(label=candidate.name, directory=candidate))

    if only is None:
        return suites

    matched = [suite for suite in suites if suite.label == only]
    if matched:
        return matched
    raise LookupError(only)


def run_suites(suites: list[Suite], io: Io, *, verbose: bool = False) -> int:
    """Run each suite, print a line per suite, return an exit code."""
    style = io.style
    environment = dict(os.environ)
    # Every suite needs the contract importable; boxes get their own directory as
    # the unittest top-level dir, so their package is already reachable.
    existing = environment.get("PYTHONPATH", "")
    environment["PYTHONPATH"] = os.pathsep.join(
        [str(contract_dir())] + ([existing] if existing else [])
    )

    width = max((len(suite.label) for suite in suites), default=0)
    total = 0
    failed: list[Suite] = []

    io.log("")
    for suite in suites:
        completed = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."],
            cwd=suite.directory,
            env=environment,
            capture_output=True,
            text=True,
        )
        output = (completed.stdout or "") + (completed.stderr or "")
        match = _RAN.search(output)
        count = int(match.group(1)) if match else 0
        total += count

        if completed.returncode == 0:
            io.log(f"  {style.ok('ok')}    {pad_end(suite.label, width)}  {style.dim(f'{count} tests')}")
            if verbose:
                io.log(_indent(output))
        else:
            failed.append(suite)
            io.log(f"  {style.danger('FAIL')}  {pad_end(suite.label, width)}  {style.dim(f'{count} tests')}")
            io.log(_indent(output))

    io.log("")
    if failed:
        io.log(f"  {style.danger(f'{len(failed)} of {len(suites)} suites failed')} · {total} tests ran")
        io.log("")
        return 1

    io.log(f"  {style.ok('all suites passed')} · {total} tests across {len(suites)} suites")
    io.log("")
    return 0


def run(io: Io, only: str | None, *, verbose: bool = False) -> int:
    """Entry point for the ``test`` shell word."""
    try:
        suites = find_suites(only)
    except LookupError:
        available = [suite.label for suite in find_suites()]
        io.error(f'  No test suite called "{only}".')
        guesses = suggest(only or "", available)
        if guesses:
            io.error(f"  Did you mean {', '.join(guesses)}?")
        io.error(f"  Available: {', '.join(available)}")
        return 2

    if not suites:
        io.log("")
        io.log("  No test suites found.")
        io.log("")
        return 0

    return run_suites(suites, io, verbose=verbose)


def _indent(text: str) -> str:
    return "\n".join(f"      {line}" for line in text.rstrip().splitlines())
