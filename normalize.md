# normalize.md

**A prompt for a coding model.** Paste this whole file into your model of choice,
attach the code you want to contribute, and it will come back shaped like a black
box that drops straight into this repo.

You can also just read it yourself — it's the authoritative spec for what a black
box is. Nothing here is enforced by a build step. It's enforced by the next person
who opens your folder.

**Black boxes are Python.** The dashboard is React, but you don't have to touch it:
the CLI and the dashboard both build themselves from the actions you declare in
Python. A custom React panel is optional, and it's the last section of this file.

---

## Your task

You are given a working piece of Python — a simulator, a solver, a model, a toy. It
might be one file or twenty. It might have a `main()`, print to stdout, read
`sys.argv`, or be a notebook cell someone pasted into a file.

Reshape it into a **black box**: a self-contained package that

1. is usable in any other project by importing one package, and
2. plugs into this repo's CLI and React dashboard without either of them knowing
   anything about it.

**Preserve the author's logic and vocabulary.** You are restructuring, not
rewriting. If their function is called `twist_layer`, it stays `twist_layer` — not
`apply_rotation`. If you think their algorithm is wrong, say so in your report at
the end; do not silently fix it.

---

## The shape you are producing

```
Blackboxes/<slug>/
├── blackbox.py            # the manifest: metadata + actions
├── pyproject.toml
├── README.md              # what it does, how to run it, what's next
├── <package_name>/        # THE ACTUAL THING. pure logic, no I/O.
│   └── __init__.py
├── tests/
│   ├── __init__.py
│   └── test_core.py       # unittest, exercising the package only
└── panel/                 # OPTIONAL custom React view
    ├── Panel.jsx
    └── panel.css
```

- `<slug>` is kebab-case and **must match the `id` in `blackbox.py`**:
  `graph-simulator`, `cube-solver`, `thistlethwaite`. It's what people type in the
  terminal.
- `<package_name>` is snake_case and **must be unique across the whole repo** —
  every box directory goes on the shared import path, so two boxes both shipping a
  package called `cube` would collide. `rubiks_cube`, `graph_sim`, `kociemba_solver`.
- `list`, `help`, `boxes` and `test` are reserved and can't be used as an `id`.

There is a working example of every one of these files in
[`Blackboxes/_template/`](Blackboxes/_template/) and a fuller one in
[`Blackboxes/rubiks-cube-simulator/`](Blackboxes/rubiks-cube-simulator/). Read them
before you start; match their style.

---

## The one rule that actually matters

> **Your core package imports nothing from the CLI, nothing from the dashboard,
> nothing from `blackbox_contract`, and nothing that does I/O.**

No `print`. No `sys.argv`. No `open`. No `input`. No `requests`. Values in, values
out.

Everything else in this document follows from that rule. It's what makes the code
reusable in someone else's project, testable without a harness, and safe to call
from a web request.

When you find I/O tangled into the logic — and you will — split it:

| You found | Where it goes |
| --- | --- |
| `print(state)` in the middle of a solve | return the state (or a list of steps); let the adapter print |
| `input()` prompting for a number | a function parameter with a sensible default |
| `open(path)` to get input | a function that takes the parsed data; the action reads the file |
| `sys.exit(1)` on bad input | `raise ValueError("...")` with a message a human can act on |
| `if __name__ == "__main__"` at the bottom | delete it; its body becomes an action |
| a global mutable `board` | pass it in and return the new one |
| `time.sleep` for animation | return the frames; let the front end pace them |

---

## File-by-file spec

### The core package

Plain functions and dataclasses. Type hints and a docstring on anything public.

```python
"""One paragraph on what this package is.

    >>> from my_thing import solve
    >>> solve(puzzle)
    ['R', 'U', "R'"]
"""

from __future__ import annotations

from dataclasses import dataclass


class MyThingError(ValueError):
    """Bad input. Subclassing ValueError is deliberate -- see below."""


def solve(puzzle: Puzzle, *, max_depth: int = 12) -> list[str]:
    """Find a solution, shortest first.

    :param max_depth: how deep to search before giving up.
    :raises MyThingError: when the puzzle is unsolvable.
    """
```

Rules:

- **Raise `ValueError`, or your own subclass of it, for bad input.** Both front ends
  treat `ValueError` as "the user's fault": one clean line, no traceback. Anything
  else — `TypeError`, `KeyError`, `AttributeError` — is reported as a bug in your
  box, which is exactly right. This is why your core needs no dependency on the
  contract to produce good errors.
- **Name the offender in the message.** These strings are user-facing copy:
  `raise ValueError(f'unknown face "{token}" (expected one of U R F D L B)')`.
- **Immutability by default.** Return new values rather than mutating arguments.
  Frozen dataclasses are your friend. Undo stacks and React state both get much
  easier, and it costs almost nothing at these sizes. If a hot loop genuinely needs
  mutation, keep it local to the function and say so in a comment.
- **Long-running work must be bounded.** Take a `max_steps` / `max_depth` / `timeout`
  rather than looping forever. An unbounded search will hang the dashboard tab that
  called it, because the bridge runs your code synchronously.
- **Standard library only, if you can manage it.** Zero dependencies means the repo
  works from a fresh clone with nothing installed, which is a real feature. If you
  genuinely need numpy, add it to your `pyproject.toml` and say why in your README.
- Split into several modules inside the package if it's more than a few hundred
  lines, and re-export the public surface from `__init__.py`.

### `blackbox.py`

Metadata plus **actions** — the one declaration both front ends read. The CLI turns
each action into a command with flags; the dashboard builds a form from the same
declaration. You write the function once and describe nothing twice.

```python
"""The plug. Glue only -- no logic in this file."""

from __future__ import annotations

from blackbox_contract import Result, action, define_blackbox
from my_thing import solve


@action(help={"max_depth": "how deep to search"})
def solve_it(puzzle: str, /, *, max_depth: int = 12) -> Result:
    """Solve a puzzle."""
    moves = solve(puzzle, max_depth=max_depth)
    return Result(data={"moves": moves}, text=f"  {' '.join(moves)}")


BLACKBOX = define_blackbox(
    id="my-thing",
    name="My Thing",
    description="One sentence, under ~90 characters.",
    author="your-github-handle",
    version="0.1.0",
    icon="🧩",
    tags=["search", "toy"],
    actions=[solve_it],
)
```

- The module must bind `BLACKBOX`. `define_blackbox` validates eagerly, so a typo
  surfaces on import rather than mid-demo.
- **The action name comes from the function name**, with underscores hyphenated:
  `do_thing` → `do-thing`. Override with `@action(name="apply")`.
- **The description comes from the first line of the docstring.** It's required.
- **Keep this file cheap to import.** The dashboard imports every manifest up front
  to build the sidebar.

#### How parameters become flags

Everything the front ends need is already in your signature:

```python
def solve(state, /, *rest: str, depth: int = 12, verbose: bool = False)
         #^^^^^     ^^^^^^^^^^   ^^^^^^^^^^^^^^   ^^^^^^^^^^^^^^^^^^^^
         #positional variadic    --depth 12        --verbose / --no-verbose
```

| Declared as | Becomes |
| --- | --- |
| `a` (no default) | a required positional |
| `a=1` (has a default) | `--a 1` |
| `a, /` (positional-only) | a positional, always — even with a default |
| `*, a` (keyword-only) | a flag, always — even without a default |
| `*rest` | a variadic positional, soaking up everything left |

**Required things are positional, optional things are flags.** Use `/` when you want
an optional argument to stay positional — that's the difference between
`blackbox my-thing run 27` and `blackbox my-thing run --start 27`.

Allowed types: `str`, `int`, `float`, `bool`, and `X | None` for "may be omitted".
Anything else is refused at import. If you need richer input, take a `str` and parse
it in your core — that parser is logic, and logic belongs in the core anyway.

#### What an action returns

```python
Result(data=..., text=...)
```

- `data` must be JSON-serialisable. It goes to the dashboard, and to `--json`.
- `text` is a human rendering for the terminal. Optional — leave it off and the CLI
  formats `data` readably.

You may also return a bare value: a `str` becomes both, anything else becomes
`data`. ANSI colour in `text` is fine and encouraged; the CLI strips it when output
is piped, and the dashboard strips it too.

Put anything a panel might want to draw into `data`. The cube box ships its colour
palette in the payload, so the palette lives in Python only and the JavaScript never
has a stale copy of it.

### `pyproject.toml`

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "blackbox-my-thing"
version = "0.1.0"
description = "One sentence."
readme = "README.md"
requires-python = ">=3.10"
license = { text = "MIT" }
authors = [{ name = "your-github-handle" }]
dependencies = []

[tool.setuptools]
packages = ["my_thing"]
```

Only the core package is listed — **not** `blackbox.py`. That's the whole
reusability story: `pip install` this and you get the logic, with no contract, no
CLI and no dashboard attached.

You don't need to install anything to work in the repo; the front ends put your
directory on the import path themselves.

### `tests/`

`unittest` from the standard library, importing **the core package only**. If a test
needs `blackbox.py`, logic leaked out of the core — move it back.

```python
from __future__ import annotations

import unittest

from my_thing import solve


class Solving(unittest.TestCase):
    def test_finds_the_known_answer(self):
        self.assertEqual(solve(EASY), ["R", "U", "R'"])

    def test_names_the_offending_token(self):
        with self.assertRaisesRegex(ValueError, 'unknown face "X"'):
            solve("X")
```

`tests/__init__.py` must exist, or `unittest discover` can't import the directory.

Cover, at minimum: the happy path with a known-correct answer; each error you raise;
and one property that would catch a subtle break — an inverse operation
round-tripping, a conservation law, a result you can verify a second way.

Run with `python blackbox.py test` from the repo root, or
`python -m unittest discover -s tests -t .` from inside your folder.

### `README.md`

Short. What it does, what it deliberately doesn't, how to run it from the CLI and in
your own project, how the data is represented, and a list of things somebody could
pick up next.

---

## The optional React panel

**Skip this on a first pass.** Without a `panel/` folder your box still gets a
working tab: the dashboard reads your action declarations and generates a form with
one field per parameter, runs the action, and shows the result. For a lot of boxes
that's genuinely enough.

Add a panel when you want a real *view* of your thing — a diagram, a grid, a chart,
an animation.

```jsx
import { useCallback, useEffect, useState } from 'react';
import './panel.css';

export default function MyThingPanel({ blackbox, call }) {
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  const run = useCallback(async () => {
    try {
      const { data } = await call('solve-it', { args: ['...'], options: { depth: 12 } });
      setResult(data);
    } catch (problem) {
      setError(problem.message);   // problem.kind is 'user' | 'bug' | 'transport'
    }
  }, [call]);

  // ...
}
```

- **Default-export one component.** It receives `blackbox` (your manifest as JSON)
  and `call(actionName, {args, options})`, which is bound to your box's actions.
- **No logic in the panel.** `call` your Python and render what comes back. If you
  are reimplementing your core in JavaScript, stop — you've just created two
  implementations that will disagree.
- **Keep one source of truth.** The cube panel holds only the list of moves made, and
  re-derives the picture by replaying from solved on every change. The picture
  therefore cannot drift from what Python thinks.
- **Prefix every CSS class with your slug** (`.my-thing-panel__row`). All panels
  share one document; an unprefixed `.row` will break somebody else's tab.
- **Never style bare element selectors** — no `button { }`, no `input { }`.
- **Use the dashboard's colour tokens**, never hard-coded colours. They flip for dark
  mode automatically: `--bb-bg`, `--bb-surface`, `--bb-surface-sunken`,
  `--bb-surface-hover`, `--bb-border`, `--bb-border-strong`, `--bb-text`,
  `--bb-text-muted`, `--bb-accent`, `--bb-accent-contrast`, `--bb-danger`,
  `--bb-font-sans`, `--bb-font-mono`. Full list in
  [`GUI-Interface/src/styles.css`](GUI-Interface/src/styles.css).
- **Catch errors and show the message.** There's a per-panel error boundary as a
  backstop, but a caught error reads far better than a boundary message.
- No new npm dependencies for a first pass.

---

## Procedure

1. **Read the code and say back what it does** in two sentences before touching
   anything. If you can't, ask rather than guess.
2. **Find the boundary.** Which functions are the idea, and which are plumbing to get
   input in and output out? The idea is the core package; the plumbing becomes
   actions.
3. **Move the idea into `<package_name>/`.** Rename only for PEP 8
   (`twistLayer` → `twist_layer`). Keep the author's concepts and their names.
4. **Cut the I/O out** using the table above. Every `print` becomes a return value.
5. **Write the tests next, not last.** They're how you find out whether step 4
   changed behaviour. Get them passing against the original's known outputs before
   you write a single line of `blackbox.py`.
6. **Write `blackbox.py`.** The old `main()` becomes one or more actions.
7. **Write `pyproject.toml` and `README.md`.**
8. **Run it:** `python blackbox.py test`, then `python blackbox.py <slug>`, then every
   action, then `npm run gui` and click the tab.
9. **Only then** consider a custom panel.
10. **Report** (see below).

---

## Acceptance checklist

Do not report done until every line is true.

- [ ] `python blackbox.py test` passes, including your new tests.
- [ ] Nothing in the core package imports `blackbox_contract`, or does any I/O.
- [ ] No `print` anywhere outside `blackbox.py`'s `text=` renderings.
- [ ] `python blackbox.py` lists the box; `python blackbox.py <slug>` shows its
      actions with sensible types and defaults.
- [ ] Every action runs, and every declared option changes its behaviour.
- [ ] A bad input prints one useful line and exits 1 — no traceback, and no "that
      looks like a bug in ..." (which would mean you raised the wrong exception type).
- [ ] `python blackbox.py <slug> <action> --json` emits valid JSON.
- [ ] `npm run gui` shows the box in the sidebar and the panel renders and runs.
- [ ] If you wrote a panel: legible in **both** light and dark mode, every class
      prefixed, no bare element selectors, and `npm run build` succeeds.
- [ ] `id` matches the folder name, and the package name is unique in the repo.
- [ ] No new dependencies, or a stated reason for each.
- [ ] The original behaviour is preserved — same inputs, same answers.

---

## Report back with

1. **What it does** — two sentences.
2. **The split** — which original functions became the core, which became actions.
3. **Behaviour changes** — anything that isn't identical to the original, and why.
   Say "none" if none.
4. **Bugs you found and did not fix** — with a line reference. You are not authorised
   to change the author's algorithm; flag it and let them decide.
5. **What's stubbed** — anything you left as a placeholder.
6. **Verification** — the actual commands you ran and their results. Not "tests
   should pass". What happened when you ran them.
