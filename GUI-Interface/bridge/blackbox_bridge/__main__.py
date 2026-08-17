"""``python -m blackbox_bridge --port 8787``"""

from __future__ import annotations

import argparse
import sys

from .server import serve


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="blackbox_bridge",
        description="Serve black box actions as JSON for the React dashboard.",
    )
    parser.add_argument("--host", default="127.0.0.1", help="loopback by default, and it should stay that way")
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--verbose", action="store_true", help="log every request")
    options = parser.parse_args(argv)

    serve(options.host, options.port, quiet=not options.verbose)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
