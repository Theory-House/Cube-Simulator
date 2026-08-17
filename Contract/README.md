# blackbox_contract

The whole agreement between a black box and the two front ends. Standard library
only — `pip install` nothing.

Neither front end knows what a cube is. No black box knows what argv or HTTP is. This
is the only thing both sides import, which is why both front ends are cheap to throw
away and rewrite.

| File | What it is |
| --- | --- |
| [actions.py](blackbox_contract/actions.py) | `@action`, `Param`, `Result`. Derives every front end's UI from a Python signature. The load-bearing part. |
| [manifest.py](blackbox_contract/manifest.py) | `define_blackbox` and the `Blackbox` dataclass, plus eager validation. |
| [discovery.py](blackbox_contract/discovery.py) | Scans `Blackboxes/*/blackbox.py` and imports it. |
| [errors.py](blackbox_contract/errors.py) | `BlackboxError`, `ContractError`, and `is_user_error` — the one place both front ends agree on whose fault something was. |

## Four decisions worth knowing about

**One declaration, two front ends.** An action's name, description, parameters, types
and defaults all come from the function itself — its name, its docstring, its
signature. The CLI renders flags from that; the bridge serialises the same thing to
JSON and the dashboard builds a form. Nobody describes their inputs twice, and the two
front ends cannot drift apart, because there's only one source.

**Required things are positional, optional things are flags** — with `/` and `*` to
override. It reads naturally for the common case (`solve(puzzle)` →
`blackbox box solve <puzzle>`) and stays explicit when you need it to
(`run(start=27, /)` keeps `start` positional). The full table is in
[actions.py](blackbox_contract/actions.py)'s module docstring and in
[normalize.md](../normalize.md).

**`ValueError` is a user error.** `is_user_error` returns True for `BlackboxError` and
for any `ValueError`. That's what lets a core package produce good error messages
while importing nothing from this package — it just raises `ValueError`, as Python
code naturally does. Everything else is treated as a bug in the box and says so.

**Discovery scans, it doesn't read a registry.** There is deliberately no central list
of boxes to edit; ten people can add ten boxes in ten branches without a merge
conflict. And a broken box is collected as a failure rather than raised, because one
person's half-finished branch must not take the dashboard down for everyone else.

## Changing it

`CONTRACT_VERSION` is semver: bump the minor when you add an optional field, the major
when you break one. Adding a required manifest field invalidates every existing box,
so bring it up in a PR first — this is the one folder where a change can break
everyone's tab at once.

[tests/test_actions.py](tests/test_actions.py) pins down exactly how a signature
becomes parameters. If you change `actions.py`, that file is where you'll find out
what you broke.

The human-readable version of the spec, aimed at both people and coding models, is
[normalize.md](../normalize.md) at the repo root. Keep the two in step.
