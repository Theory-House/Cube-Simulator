# Template black box

Copy this folder, rename two things, and you have a working black box in about five
minutes. Folders starting with `_` are skipped by discovery, so this one never shows up
in the dashboard or the CLI list — it exists to be copied.

```bash
cp -r Blackboxes/_template Blackboxes/my-thing               # macOS / Linux
Copy-Item -Recurse Blackboxes/_template Blackboxes/my-thing  # PowerShell
```

Then:

1. **Rename the `template_box/` package** to something unique in the repo —
   `my_thing`. Every box directory goes on the shared import path, so two boxes with
   the same package name would collide.
2. **`blackbox.py`** — set `id` (must match your folder name), `name`, `description`,
   `author`, `icon`, and fix the import.
3. **`pyproject.toml`** — set `name` and `packages`.
4. **The package** — replace the Collatz placeholder with your actual thing.
5. `python blackbox.py test` then `python blackbox.py my-thing` — you're in.

The one rule that matters: **your package imports nothing from the CLI, nothing from
the dashboard, nothing from `blackbox_contract`, and nothing that does I/O.** If that
holds, your box is reusable everywhere and both front ends stay thin enough to rewrite
on a whim.

## What each file is for

| File | Why it's here |
| --- | --- |
| `template_box/__init__.py` | The core. Pure functions, `ValueError` on bad input. |
| `blackbox.py` | The manifest: metadata plus `@action` functions. Glue only. |
| `tests/test_core.py` | `unittest`, importing the core only. |
| `pyproject.toml` | Makes the core `pip install`-able on its own. |
| `panel/` | **Optional.** Delete it and you still get a generated dashboard tab. |

## About that optional panel

Without `panel/`, the dashboard reads your action declarations and builds a form —
one field per parameter, a Run button, the result. For a lot of boxes that's genuinely
enough, and it means **you never have to write JavaScript**.

The included panel is the upgrade path: a real view of the thing. Delete it if you
don't want one, or keep it as a starting point.

## The placeholder

Collatz: halve if even, `3n+1` if odd, stop at 1. A fine excuse to see the shape of
things — a pure function in the core, two actions with different parameter styles, and
a panel that draws the sequence.

Note the `/` in `def run(start: int = 27, /, ...)`. That's what keeps `start`
positional despite having a default, so the command reads `run 27` rather than
`run --start 27`. Without it, anything with a default becomes a flag.

Full spec: [normalize.md](../../normalize.md) at the repo root.
