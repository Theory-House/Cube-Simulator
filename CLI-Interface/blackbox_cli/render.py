"""Everything the shell prints that isn't a black box's own output."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

from blackbox_contract import Action, Blackbox, Param, Result

from .io import Io, pad_end, truncate

USAGE: tuple[tuple[str, str], ...] = (
    ("blackbox", "list every black box"),
    ("blackbox <box>", "show what one box can do"),
    ("blackbox <box> <action> [options]", "run an action"),
    ("blackbox test [box]", "run the test suites"),
    ("blackbox help", "this"),
)


def print_list(io: Io, boxes: Sequence[Blackbox], *, with_usage: bool) -> None:
    style = io.style
    io.log("")

    if not boxes:
        io.log(f"  No black boxes yet. Copy {style.accent('Blackboxes/_template')} to start one.")
        io.log("")
        return

    io.log(f"  {style.bold('Black boxes')}")
    io.log("")
    width = max(len(box.id) for box in boxes)
    for box in boxes:
        io.log(
            f"    {style.accent(pad_end(box.id, width))}  "
            f"{pad_end(truncate(box.description, 58), 58)}  "
            f"{style.dim('@' + box.author)}"
        )
    io.log("")

    if with_usage:
        io.log(f"  Run one with          {style.dim('blackbox <box> <action>')}")
        io.log(f"  See a box's actions   {style.dim('blackbox <box>')}")
        io.log("")


def print_help(io: Io, boxes: Sequence[Blackbox]) -> None:
    style = io.style
    io.log("")
    io.log(f"  {style.bold('blackbox')} {style.dim('— n black boxes, one CLI')}")
    io.log("")
    io.log(f"  {style.bold('Usage')}")
    width = max(len(pattern) for pattern, _ in USAGE)
    for pattern, description in USAGE:
        io.log(f"    {pad_end(pattern, width)}  {style.dim(description)}")
    print_list(io, boxes, with_usage=False)
    io.log(f"  {style.dim('--json   print the action result as JSON instead of text')}")
    io.log(f"  {style.dim('--trace  show a full traceback when something breaks')}")
    io.log("")


def print_box(io: Io, box: Blackbox) -> None:
    style = io.style
    io.log("")
    io.log(f"  {style.bold(box.name)} {style.dim(f'v{box.version} · @{box.author}')}")
    io.log(f"  {box.description}")
    if box.tags:
        io.log(f"  {style.dim(' '.join('#' + tag for tag in box.tags))}")
    io.log("")
    io.log(f"  {style.bold('Actions')}")

    signatures = [f"{action.name} {action.usage}".strip() for action in box.actions]
    width = max((len(signature) for signature in signatures), default=0)

    for action, signature in zip(box.actions, signatures):
        io.log(f"    {style.accent(pad_end(signature, width))}  {style.dim(action.description)}")
        for param in action.options:
            io.log(f"    {' ' * width}  {style.dim(_option_line(param))}")

    io.log("")
    if box.actions:
        io.log(f"  {style.dim(f'e.g. blackbox {box.id} {box.actions[0].name}')}")
        io.log("")


def print_action_help(io: Io, box: Blackbox, action: Action) -> None:
    style = io.style
    io.log("")
    io.log(f"  {style.bold(f'blackbox {box.id} {action.name} {action.usage}'.strip())}")
    io.log(f"  {action.description}")

    if action.positionals:
        io.log("")
        io.log(f"  {style.bold('Arguments')}")
        width = max(len(param.cli_name) for param in action.positionals)
        for param in action.positionals:
            note = "one or more" if param.variadic else ("required" if param.required else "optional")
            detail = f"{param.type.__name__}, {note}"
            if param.help:
                detail += f" -- {param.help}"
            io.log(f"    {style.accent(pad_end(param.cli_name, width))}  {style.dim(detail)}")

    if action.options:
        io.log("")
        io.log(f"  {style.bold('Options')}")
        for param in action.options:
            io.log(f"    {style.dim(_option_line(param))}")

    io.log("")


def _option_line(param: Param) -> str:
    flag = f"--{param.cli_name}"
    if param.type is bool:
        flag += f" / --no-{param.cli_name}"
    else:
        flag += f" <{param.type.__name__}>"

    detail = param.help or ""
    if not param.required and param.default not in (None, (), ""):
        detail += f" (default: {param.default})" if detail else f"(default: {param.default})"
    return f"{pad_end(flag, 34)}{detail}".rstrip()


def print_result(io: Io, result: Result, *, as_json: bool) -> None:
    """Show what an action returned.

    ``--json`` dumps ``result.data`` for piping into something else. Otherwise we
    print ``result.text`` if the box supplied one, and fall back to formatting
    ``result.data`` if it didn't -- so an action that just returns a dict still
    prints something readable.
    """
    if as_json:
        io.json(result.data)
        return

    if result.text is not None:
        io.log(result.text)
        return

    io.log(_format_data(result.data))


def _format_data(data: Any) -> str:
    if data is None:
        return "  (no output)"
    if isinstance(data, str):
        return f"  {data}"
    if isinstance(data, dict):
        if not data:
            return "  (empty)"
        width = max(len(str(key)) for key in data)
        return "\n".join(f"  {str(key):<{width}}  {_compact(value)}" for key, value in data.items())
    if isinstance(data, (list, tuple)):
        return "\n".join(f"  {_compact(item)}" for item in data) or "  (empty)"
    return f"  {data}"


def _compact(value: Any) -> str:
    if isinstance(value, (str, int, float, bool)) or value is None:
        return str(value)
    if isinstance(value, (list, tuple)) and all(
        isinstance(item, (str, int, float, bool)) for item in value
    ):
        return " ".join(str(item) for item in value)
    return json.dumps(value, ensure_ascii=False, default=str)
