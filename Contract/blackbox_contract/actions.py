"""Actions: the one declaration that both front ends read.

A black box exposes *actions* -- plain Python functions marked with ``@action``.
The CLI turns each one into a command with flags; the HTTP bridge turns each one
into an endpoint, and the dashboard builds a form from it. You write the function
once and describe nothing twice, because everything the front ends need is already
in the signature:

    @action(help={"moves": "how many moves"})
    def scramble(*, moves: int = 20, seed: int | None = None) -> Result:
        '''Scramble a cube and show where it ended up.'''
        ...

- the **name** comes from the function name (``do_thing`` -> ``do-thing``)
- the **description** comes from the first line of the docstring
- the **parameters, types and defaults** come from the signature

How a parameter shows up on the command line follows from how you declared it:

    def solve(state, /, *rest: str, depth: int = 12, verbose: bool = False)
             ^^^^^         ^^^^^^^       ^^^^^              ^^^^^
             positional    variadic      --depth 12         --verbose / --no-verbose

The rule in full:

===========================  ==========================================
declared as                  becomes
===========================  ==========================================
``a`` (no default)           a required positional
``a=1`` (has a default)      ``--a 1``
``a, /``  positional-only    a positional, always
``*, a``  keyword-only       a flag, always
``*rest``                    a variadic positional, soaking up the rest
===========================  ==========================================

The middle row is the one worth remembering: **required things are positional,
optional things are flags.** Use ``/`` or ``*`` when you want to override that.
"""

from __future__ import annotations

import inspect
import types
import typing
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from .errors import BlackboxError, ContractError

#: Types a parameter may be annotated with. Anything else is rejected at import
#: time, because both front ends have to be able to build a widget for it.
SUPPORTED_TYPES: tuple[type, ...] = (str, int, float, bool)

_TRUE = {"true", "1", "yes", "y", "on"}
_FALSE = {"false", "0", "no", "n", "off"}


class _Required:
    """Sentinel for "this parameter has no default"."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __repr__(self) -> str:
        return "<required>"

    def __bool__(self) -> bool:
        return False


REQUIRED = _Required()


@dataclass(frozen=True, slots=True)
class Param:
    """One parameter of an action, as both front ends see it."""

    name: str
    """The Python name, snake_case, exactly as in the signature."""

    type: type
    """One of :data:`SUPPORTED_TYPES`."""

    positional: bool
    variadic: bool
    default: Any
    """:data:`REQUIRED` when there isn't one."""

    optional: bool = False
    """True when annotated ``X | None`` -- i.e. ``None`` is a legal value."""

    help: str = ""

    @property
    def required(self) -> bool:
        return self.default is REQUIRED

    @property
    def cli_name(self) -> str:
        """``max_depth`` -> ``max-depth``."""
        return self.name.replace("_", "-")

    def coerce(self, value: Any) -> Any:
        """Turn a string (from argv) or a JSON value (from the bridge) into the
        declared type.

        :raises BlackboxError: naming the flag, so the message is actionable.
        """
        where = f"<{self.cli_name}>" if self.positional else f"--{self.cli_name}"

        if value is None:
            if self.optional:
                return None
            raise BlackboxError(f"{where} may not be empty")

        if self.type is bool:
            if isinstance(value, bool):
                return value
            text = str(value).strip().lower()
            if text in _TRUE:
                return True
            if text in _FALSE:
                return False
            raise BlackboxError(f'{where} expects true or false (got "{value}")')

        if self.type in (int, float):
            if isinstance(value, bool):
                raise BlackboxError(f"{where} expects a number, not a flag")
            try:
                return self.type(value)
            except (TypeError, ValueError):
                kind = "an integer" if self.type is int else "a number"
                raise BlackboxError(f'{where} expects {kind} (got "{value}")') from None

        if isinstance(value, bool):
            raise BlackboxError(f"{where} expects a value")
        return str(value)

    def to_json(self) -> dict[str, Any]:
        """The shape the dashboard builds its form widgets from."""
        return {
            "name": self.name,
            "cliName": self.cli_name,
            "type": self.type.__name__,
            "positional": self.positional,
            "variadic": self.variadic,
            "required": self.required,
            "optional": self.optional,
            "default": None if self.required else self.default,
            "help": self.help,
        }


@dataclass(frozen=True, slots=True)
class Result:
    """What an action hands back.

    Two audiences, one return value:

    - ``data`` is JSON-serialisable and goes to the dashboard.
    - ``text`` is a human rendering for the terminal. Leave it off and the CLI
      pretty-prints ``data`` instead.

    An action may also return a bare value; see :func:`as_result`.
    """

    data: Any = None
    text: str | None = None


def as_result(value: Any) -> Result:
    """Normalise whatever an action returned.

    - a :class:`Result` passes through
    - a ``str`` becomes both the data and the text (it's already human-readable)
    - anything else becomes ``Result(data=value)``
    """
    if isinstance(value, Result):
        return value
    if isinstance(value, str):
        return Result(data=value, text=value)
    return Result(data=value)


@dataclass(frozen=True, slots=True)
class Action:
    """A callable a front end can offer to a user."""

    name: str
    description: str
    params: tuple[Param, ...]
    handler: Callable[..., Any]

    @property
    def positionals(self) -> tuple[Param, ...]:
        return tuple(p for p in self.params if p.positional)

    @property
    def options(self) -> tuple[Param, ...]:
        return tuple(p for p in self.params if not p.positional)

    @property
    def usage(self) -> str:
        """``<state> [moves...]``, for help output."""
        parts = []
        for param in self.positionals:
            token = f"{param.cli_name}..." if param.variadic else param.cli_name
            parts.append(f"<{token}>" if param.required else f"[{token}]")
        return " ".join(parts)

    def call(self, args: Sequence[Any] = (), options: Mapping[str, Any] | None = None) -> Result:
        """Bind arguments, coerce them, run the handler, normalise the result.

        Unknown options are rejected rather than ignored: a silently-dropped
        ``--movs 8`` is a genuinely awful way to lose half an hour.

        :raises BlackboxError: on anything the user can fix.
        """
        supplied = dict(options or {})
        remaining = list(args)
        bound_args: list[Any] = []

        for param in self.positionals:
            if param.variadic:
                bound_args.extend(param.coerce(value) for value in remaining)
                remaining = []
            elif remaining:
                bound_args.append(param.coerce(remaining.pop(0)))
            elif param.required:
                raise BlackboxError(f"missing argument <{param.cli_name}>")
            else:
                bound_args.append(param.default)

        if remaining:
            raise BlackboxError(
                f'unexpected extra argument "{remaining[0]}"'
                + (f" -- {self.name} takes {self.usage}" if self.usage else "")
            )

        bound_kwargs: dict[str, Any] = {}
        for param in self.options:
            if param.name in supplied:
                bound_kwargs[param.name] = param.coerce(supplied.pop(param.name))

        if supplied:
            unknown = sorted(supplied)[0].replace("_", "-")
            known = ", ".join(f"--{p.cli_name}" for p in self.options) or "none"
            raise BlackboxError(f'unknown option "--{unknown}" (this action takes {known})')

        return as_result(self.handler(*bound_args, **bound_kwargs))

    def to_json(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "usage": self.usage,
            "params": [param.to_json() for param in self.params],
        }


def action(
    func: Callable[..., Any] | None = None,
    *,
    name: str | None = None,
    help: Mapping[str, str] | None = None,
) -> Any:
    """Mark a function as an action.

    Usable bare or with arguments::

        @action
        def show(): ...

        @action(name="apply", help={"state": "54-character facelet string"})
        def apply_algorithm(algorithm, /, *, state: str | None = None): ...

    The function is returned unchanged, so it stays directly importable and
    testable. The derived :class:`Action` is stashed on it as
    ``__blackbox_action__``.
    """
    hints = dict(help or {})

    def decorate(target: Callable[..., Any]) -> Callable[..., Any]:
        target.__blackbox_action__ = _build_action(target, name, hints)  # type: ignore[attr-defined]
        return target

    return decorate if func is None else decorate(func)


def action_of(target: Any) -> Action:
    """Pull the :class:`Action` off a decorated function.

    :raises ContractError: when the function wasn't decorated.
    """
    found = getattr(target, "__blackbox_action__", None)
    if not isinstance(found, Action):
        label = getattr(target, "__name__", repr(target))
        raise ContractError(f'"{label}" is listed in actions=[...] but has no @action decorator')
    return found


def _build_action(
    func: Callable[..., Any], name: str | None, hints: Mapping[str, str]
) -> Action:
    label = getattr(func, "__name__", repr(func))
    signature = inspect.signature(func)

    try:
        annotations = typing.get_type_hints(func)
    except Exception as error:  # a forward reference that doesn't resolve
        raise ContractError(f"could not read type hints of {label}(): {error}") from None

    docstring = inspect.getdoc(func) or ""
    description = next((line.strip() for line in docstring.splitlines() if line.strip()), "")
    if not description:
        raise ContractError(f"{label}() needs a docstring -- its first line is shown in help")

    unknown_hints = set(hints) - set(signature.parameters)
    if unknown_hints:
        raise ContractError(
            f"{label}() has help for parameters it does not take: {', '.join(sorted(unknown_hints))}"
        )

    params: list[Param] = []
    for parameter in signature.parameters.values():
        if parameter.kind is inspect.Parameter.VAR_KEYWORD:
            raise ContractError(f"{label}() may not take **kwargs -- name your options")

        base, optional = _unwrap_type(annotations.get(parameter.name, str), label, parameter.name)
        variadic = parameter.kind is inspect.Parameter.VAR_POSITIONAL

        if variadic:
            positional = True
        elif parameter.kind is inspect.Parameter.POSITIONAL_ONLY:
            positional = True
        elif parameter.kind is inspect.Parameter.KEYWORD_ONLY:
            positional = False
        else:
            # Required things are positional, optional things are flags.
            positional = parameter.default is inspect.Parameter.empty

        if variadic:
            default: Any = ()
        elif parameter.default is inspect.Parameter.empty:
            default = REQUIRED
        else:
            default = parameter.default

        params.append(
            Param(
                name=parameter.name,
                type=base,
                positional=positional,
                variadic=variadic,
                default=default,
                optional=optional,
                help=hints.get(parameter.name, ""),
            )
        )

    _check_binding_order(params, label)

    return Action(
        name=name or label.replace("_", "-").strip("-"),
        description=description,
        params=tuple(params),
        handler=func,
    )


def _unwrap_type(annotation: Any, label: str, parameter: str) -> tuple[type, bool]:
    """``int | None`` -> ``(int, True)``; ``str`` -> ``(str, False)``."""
    if annotation is Any or annotation is inspect.Parameter.empty:
        return str, False

    origin = typing.get_origin(annotation)
    if origin in (typing.Union, types.UnionType):
        members = [arg for arg in typing.get_args(annotation) if arg is not type(None)]
        optional = len(members) != len(typing.get_args(annotation))
        if len(members) != 1:
            raise ContractError(
                f"{label}() parameter '{parameter}': only 'X' or 'X | None' are supported, "
                f"got {annotation}"
            )
        base, _ = _unwrap_type(members[0], label, parameter)
        return base, optional

    if annotation not in SUPPORTED_TYPES:
        supported = ", ".join(t.__name__ for t in SUPPORTED_TYPES)
        raise ContractError(
            f"{label}() parameter '{parameter}' is annotated {annotation!r}; "
            f"actions may only take {supported} (or 'X | None'). "
            "Take a string and parse it in your core."
        )
    return annotation, False


def _check_binding_order(params: Sequence[Param], label: str) -> None:
    """A variadic soaks up everything after it, so nothing positional may follow,
    and everything before it must itself be positional -- otherwise there is no
    way to pass the variadic without also passing the flags in between."""
    variadic_at = next((i for i, p in enumerate(params) if p.variadic), None)
    if variadic_at is None:
        return

    if any(p.variadic for p in params[variadic_at + 1 :]):
        raise ContractError(f"{label}() may only take one *variadic parameter")

    before = params[:variadic_at]
    if not all(p.positional for p in before):
        offenders = ", ".join(p.name for p in before if not p.positional)
        raise ContractError(
            f"{label}() has *{params[variadic_at].name} after keyword parameter(s) {offenders}; "
            "put the variadic first or make them keyword-only with *"
        )
