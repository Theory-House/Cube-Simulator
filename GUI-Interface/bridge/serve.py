#!/usr/bin/env python3
"""Run the bridge on its own, without Vite:

    python GUI-Interface/bridge/serve.py --port 8787

You normally don't need this -- ``npm run gui`` starts the bridge for you and
restarts it when you edit a box. It's here for poking at the API with curl, and for
when you want the server's output in its own window.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

for shared in (ROOT / "Contract", HERE):
    entry = str(shared)
    if entry not in sys.path:
        sys.path.insert(0, entry)

from blackbox_bridge.__main__ import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
