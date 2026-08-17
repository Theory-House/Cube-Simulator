"""The ``io`` object handed to every action, plus terminal styling.

Actions write through this rather than calling ``print`` so they stay testable and
reusable: swap in a string-collecting stream and you can assert on output.

When stdout is not a terminal -- piped, redirected, or ``NO_COLOR`` is set -- every
ANSI escape is stripped on the way out. That means a black box can emit colour
unconditionally and still produce clean text in a pipe.
"""

from __future__ import annotations

import json
import os
import re
import sys
from typing import Any, TextIO

_ANSI = re.compile(r"\033\[[0-9;]*m")

_CODES = {
    "bold": "\033[1m",
    "dim": "\033[2m",
    "accent": "\033[36m",
    "danger": "\033[31m",
    "warn": "\033[33m",
    "ok": "\033[32m",
}
_RESET = "\033[0m"


def strip_ansi(text: str) -> str:
    return _ANSI.sub("", text)


def display_width(text: str) -> int:
    """Visible width, ignoring escape codes, for lining columns up."""
    return len(strip_ansi(text))


def pad_end(text: str, width: int) -> str:
    return text + " " * max(0, width - display_width(text))


def truncate(text: str, width: int) -> str:
    """Cut to ``width`` visible characters with an ellipsis."""
    plain = str(text)
    return plain if len(plain) <= width else plain[: width - 1].rstrip() + "…"


class Style:
    """Colour helpers that become no-ops when colour is off."""

    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def _wrap(self, code: str, text: Any) -> str:
        return f"{code}{text}{_RESET}" if self.enabled else str(text)

    def bold(self, text: Any) -> str:
        return self._wrap(_CODES["bold"], text)

    def dim(self, text: Any) -> str:
        return self._wrap(_CODES["dim"], text)

    def accent(self, text: Any) -> str:
        return self._wrap(_CODES["accent"], text)

    def danger(self, text: Any) -> str:
        return self._wrap(_CODES["danger"], text)

    def warn(self, text: Any) -> str:
        return self._wrap(_CODES["warn"], text)

    def ok(self, text: Any) -> str:
        return self._wrap(_CODES["ok"], text)


class Io:
    """Everything an action is allowed to write to."""

    def __init__(
        self,
        stdout: TextIO | None = None,
        stderr: TextIO | None = None,
        *,
        color: bool | None = None,
    ) -> None:
        self.stdout = stdout if stdout is not None else sys.stdout
        self.stderr = stderr if stderr is not None else sys.stderr
        if color is None:
            color = (
                bool(getattr(self.stdout, "isatty", lambda: False)())
                and not os.environ.get("NO_COLOR")
                and os.environ.get("TERM") != "dumb"
            )
        self.color = color
        self.style = Style(color)

    def _clean(self, text: str) -> str:
        return text if self.color else strip_ansi(text)

    def log(self, *parts: Any) -> None:
        """One line to stdout."""
        self.stdout.write(self._clean(" ".join(str(part) for part in parts)) + "\n")

    def write(self, text: Any) -> None:
        """Raw, no trailing newline."""
        self.stdout.write(self._clean(str(text)))

    def error(self, *parts: Any) -> None:
        """One line to stderr, in red."""
        message = " ".join(str(part) for part in parts)
        self.stderr.write(self._clean(self.style.danger(message)) + "\n")

    def warn(self, *parts: Any) -> None:
        """One line to stderr, in amber."""
        message = " ".join(str(part) for part in parts)
        self.stderr.write(self._clean(self.style.warn(message)) + "\n")

    def json(self, value: Any) -> None:
        """Pretty-printed JSON to stdout, never colourised."""
        self.stdout.write(json.dumps(value, indent=2, ensure_ascii=False, default=str) + "\n")
