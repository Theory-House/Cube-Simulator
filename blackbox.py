#!/usr/bin/env python3
"""The ``blackbox`` command.

    python blackbox.py                      list every black box
    python blackbox.py <box>                show what one box can do
    python blackbox.py <box> <action> ...   run an action
    python blackbox.py test                 run every test suite

Nothing to install and no virtualenv to activate -- this puts the shared packages
on the import path itself. Python 3.10 or newer.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# A default Windows console is not UTF-8, and somebody's box description or an
# ellipsis in our own help text should not crash the CLI. Replacement characters
# are ugly; a traceback is worse.
for _stream in (sys.stdout, sys.stderr):
    _reconfigure = getattr(_stream, "reconfigure", None)
    if _reconfigure is not None:
        try:
            _reconfigure(errors="replace")
        except (ValueError, OSError):  # pragma: no cover -- exotic stream
            pass

for shared in (ROOT / "Contract", ROOT / "CLI-Interface"):
    entry = str(shared)
    if entry not in sys.path:
        sys.path.insert(0, entry)

if sys.version_info < (3, 10):  # pragma: no cover
    raise SystemExit(
        f"blackbox needs Python 3.10 or newer (this is {sys.version.split()[0]})"
    )

from blackbox_cli import main  # noqa: E402  -- must follow the sys.path setup

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
