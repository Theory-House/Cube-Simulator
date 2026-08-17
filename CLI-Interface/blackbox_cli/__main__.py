"""Allows ``python -m blackbox_cli`` when this directory is on the import path.

The usual entry point is ``python blackbox.py`` at the repo root, which sets that
up for you.
"""

from __future__ import annotations

import sys

from .main import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
