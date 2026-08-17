# Cube Simulator

**n black boxes, one CLI and one dashboard.**

A playground for treating the Rubik's Cube — and whatever else catches your eye — as
a computational model. Everybody builds their own black box **in Python**. The repo's
job is to make sure they all light up in the same window without anyone having to
agree on anything first.

```bash
python blackbox.py        # list the black boxes, run them from the terminal
python blackbox.py test   # 148 tests, all of them Python
npm install && npm run gui   # the React dashboard, one tab per black box
```

Python 3.10+ for the boxes and the CLI. Node 20+ only if you want the dashboard.
Nothing to `pip install` — the whole thing runs on the standard library.

---

## What this is

The cube is a wonderful excuse. It's 4.3 × 10¹⁹ states, a group with a very small
generating set, a graph with a diameter of exactly 20, a search problem, a constraint
problem, and a thing you can hold in your hand and be wrong about. Pick whichever of
those you find interesting.

So: **no single monolithic program.** Instead, everyone builds a **black box** — a
self-contained model, simulator, solver or visualiser that works on its own and also
plugs into a shared dashboard. Yours might be:

- `rubiks-cube-simulator` — the cube itself. Turns, scrambles, state. ✅ exists
- `graph-simulator` — graphs, traversals, paths. ✅ exists as a stub, up for grabs
- `cube-solver` — Kociemba, Thistlethwaite, IDA*, or beam search. Nobody's started.
- `state-space-explorer` — how far can you get from solved in n moves?
- `pattern-library` — algorithms, commutators, conjugates, and what they do
- `cube-renderer` — an actual 3D cube you can drag
- `god-number-hunter` — good luck, and please tell us what you learn
- something with nothing to do with cubes. Genuinely fine. See the culture section.

Two boxes never import each other unless they want to. Add one and nothing else in
the repo needs to change — no registry file to edit, no merge conflict to resolve.

---

## The culture

This is a video game. We're here for the fun of the thing.

**Low stress, no expectations.** Nobody is on the hook for anything. There's no
sprint, no deadline, no standup. Push when you feel like pushing. Vanish for three
weeks and come back — your branch will be exactly where you left it.

**Half-finished is welcome.** A broken box shows up in the dashboard with an error
message inside its own tab, and the CLI lists it as a warning and carries on with
everything else. That's deliberate. Push the thing that doesn't work yet.

**Abandonment is fine and expected.** If you lose interest, say so — or don't. Set
`author="up-for-grabs"` in your manifest and somebody else can pick it up. No hard
feelings in either direction. Most of these ideas will die and that's the normal
outcome of playing.

**Use the AI. Obviously.** That's part of why this is fun right now — things that used
to take a weekend take twenty minutes. There's a whole file,
[normalize.md](normalize.md), whose entire job is to be pasted into a model along
with your code. Use it. Nobody is scoring you on how much you typed by hand. What
matters is that the thing works and the next person can read it.

**Off-topic is on-topic.** The template box is a Collatz visualiser, which has nothing
to do with cubes. If a thing is fun to build and fun to look at, build it.

**One real request: leave the door open behind you.** A short README, honest comments
about the tricky parts, and a note on what you'd do next. Not for process — because
six months from now, someone (probably you) will open your folder and want to keep
playing, and five minutes of writing now buys them an afternoon.

---

## Get it running

**The CLI** — Python only, nothing to install:

```bash
python blackbox.py                                       # list every box
python blackbox.py rubiks-cube-simulator                 # what can this one do?
python blackbox.py rubiks-cube-simulator scramble --moves 25 --seed 42
python blackbox.py rubiks-cube-simulator apply R U R\' U\'
python blackbox.py graph-simulator path a f
python blackbox.py graph-simulator bfs 1 --graph "1 2; 2 3; 3 1"
```

Useful anywhere: `--help` on a box or an action, `--json` to pipe the result into
something else, `--trace` for a full traceback when something breaks.

**The dashboard**:

```bash
npm install     # once
npm run gui     # http://localhost:5173
```

Left rail is one tab per black box. The URL hash tracks the tab, so
`#rubiks-cube-simulator` is a link you can send someone. Editing any `.py` file
restarts the Python side automatically.

**The tests**:

```bash
python blackbox.py test                          # everything
python blackbox.py test rubiks-cube-simulator    # one suite
```

---

## What a black box actually is

A folder under `Blackboxes/` with a Python package and a manifest:

```
Blackboxes/your-thing/
├── blackbox.py         # the manifest: metadata + actions
├── your_thing/         # THE ACTUAL THING. pure logic, no I/O.
├── tests/
├── pyproject.toml
└── panel/Panel.jsx     # OPTIONAL custom React view
```

The manifest declares **actions** — plain Python functions:

```python
@action(help={"moves": "how many moves"})
def scramble(*, moves: int = 20, seed: int | None = None) -> Result:
    """Scramble a cube and show where it ended up."""
    cube, algorithm = Cube.scrambled(moves=moves, seed=seed)
    return Result(data={"state": cube.facelets}, text=ascii_net(cube))


BLACKBOX = define_blackbox(
    id="your-thing", name="Your Thing", author="your-handle",
    description="One sentence.", version="0.1.0", icon="🧩",
    actions=[scramble],
)
```

That single declaration is all either front end ever sees. Everything they need is
already in the signature — names, types, defaults — so:

- the **CLI** turns it into `blackbox your-thing scramble --moves 25 --seed 42`
- the **dashboard** builds a form from the same parameters, runs it, shows the result

**Which means you never have to touch React.** A Python-only box gets a real,
working dashboard tab for free. A custom `panel/Panel.jsx` is an *upgrade* for when
you want a proper view of your thing — the cube has one, the graph box doesn't.

**The one rule:** your core package imports nothing from the CLI, nothing from the
dashboard, nothing from `blackbox_contract`, and nothing that does I/O. Values in,
values out.

That single constraint is what buys everything else:

- **Your box works outside this repo.** `pip install -e Blackboxes/your-thing` gives
  someone your logic with no contract, no CLI and no dashboard attached.
- **Your tests are just functions.** No harness, no mocking stdout.
- **Both front ends are disposable.** If the dashboard turns out to be the wrong
  shape, we rewrite it and nobody's logic moves.
- **The same code runs in a terminal and in a browser tab.**

---

## How the dashboard reaches Python

The boxes are Python and the dashboard is React, so something has to sit between
them. That something is a ~200-line standard-library HTTP server:

```
┌──────────────┐   HTTP/JSON    ┌───────────────┐   in-process   ┌──────────────┐
│ React panels │ ──── /api ───▶ │ bridge        │ ─── import ──▶ │ Blackboxes/  │
│ (Vite :5173) │ ◀───────────── │ (:8787)       │                │ *.py         │
└──────────────┘                └───────────────┘                └──────────────┘
        ▲                                                               ▲
        └──── proxied, so the browser sees one origin ──┐               │
                                                        │   no HTTP at all
                              python blackbox.py ───────┴───────────────┘
```

`npm run gui` starts both halves and proxies `/api` to the bridge, so there's one
command and no CORS. It also watches `Blackboxes/**/*.py` and restarts the Python
side when you save, because Python has no hot reload.

The CLI skips all of this and calls your action directly, in the same process.

Worth knowing:

- The bridge binds to **loopback only** and sends no CORS headers, so a random web
  page can't reach it. `POST` requires `Content-Type: application/json`, which forces
  a preflight we never answer — that's the CSRF gate.
- If it can't find an interpreter, look for a `[bridge]` line in the `npm run gui`
  terminal. Set `PYTHON` to point at a specific one:
  `PYTHON=.venv/bin/python npm run gui`.
- You can run it alone for poking with curl:
  `python GUI-Interface/bridge/serve.py`.

---

## Adding your own

```bash
cp -r Blackboxes/_template Blackboxes/my-thing              # macOS / Linux
Copy-Item -Recurse Blackboxes/_template Blackboxes/my-thing # PowerShell
```

Then rename the `template_box` package, set `id` in `blackbox.py` to match your
folder name, and put your idea in the package. Save — the CLI rescans on every run
and the dashboard's Python side restarts on its own. **There is no registry to
edit**, which is precisely so that ten people can add ten boxes in ten branches and
none of them conflict on merge.

The template is a working Collatz toy so you can see the shape before you delete it.
`Blackboxes/rubiks-cube-simulator/` is the fuller worked example.

**Already have code?** That's what [normalize.md](normalize.md) is for — paste it into
a coding model along with your files and it comes back in this shape.

Two naming rules, both because everything shares one import path:

- Folders starting with `_` are skipped by both front ends — that's why `_template`
  isn't a tab.
- Your **package** name must be unique in the repo (`rubiks_cube`, `graph_sim`), and
  `list` / `help` / `boxes` / `test` are reserved as box **ids**.

---

## Branches

```
main ─────────●───────────────●──────────      always works. demo off this.
               ╲             ╱
dev ────────●───●───●───●───●──────────────    integration. everything lands here.
             ╲     ╱     ╲
fadel ────────●───●        ╲                   your branch, named after you
                            ╲
sam ────────────────●────────●
```

| Branch | What it's for |
| --- | --- |
| `main` | Always runs. `python blackbox.py test` passes and `npm run gui` works, no exceptions. Only ever merged from `dev`. |
| `dev` | Integration. Where your work lands. May briefly be scruffy; shouldn't be broken. |
| `<your-name>` | Yours. Named after you: `fadel`, `sam`, `alex`. Do whatever you want in here. |
| `<your-name>/<thing>` | Optional, for parallel threads: `fadel/3d-renderer`, `fadel/kociemba`. |

The flow:

```bash
git checkout dev && git pull
git checkout -b your-name          # once; after that just keep using it
# ... build ...
git push -u origin your-name
# open a PR into dev
```

**Rules, such as they are:**

1. **Don't commit to `main`.** It's the branch we demo from.
2. **Branch off `dev`**, and pull before you start so you're not merging a month of
   drift.
3. **PR into `dev`.** A review is a nice-to-have, not a gate — if nobody's looked in a
   day or two, merge it yourself.
4. **You own your own folder.** Inside `Blackboxes/<yours>/` you need nobody's
   permission for anything.
5. **Touching shared code** — `Contract/`, `CLI-Interface/`, `GUI-Interface/` — is also
   fine, just mention it in the PR, because it's the code that can break everyone
   else's tab at once.
6. **Force-push your own branch** as much as you like. Never anyone else's.

---

## Who is building what

Claim a row when you start. Editing this table is the whole onboarding process.

| Who | Handle | Branch | Black box | State |
| --- | --- | --- | --- | --- |
| Fadel | `@fadel` | `fadel` | [`rubiks-cube-simulator`](Blackboxes/rubiks-cube-simulator) | 🟢 works, custom panel |
| Fadel | `@fadel` | `fadel` | [`rubiks-state-graph`](Blackboxes/rubiks-state-graph) | 🟢 works, custom panel |
| — | — | — | [`graph-simulator`](Blackboxes/graph-simulator) | 🟡 stub, **up for grabs** |
| you? | | | `cube-solver` | ⚪ nobody's started |
| you? | | | `cube-renderer` (3D) | ⚪ nobody's started |

🟢 works · 🟡 in progress · 🔴 broken and known · ⚪ unclaimed

---

## Repo map

| Path | What lives there |
| --- | --- |
| [Blackboxes/](Blackboxes/) | Everybody's boxes. One folder each. This is where the fun is. |
| [Blackboxes/_template/](Blackboxes/_template/) | Copy this to start. Skipped by both front ends. |
| [Contract/](Contract/) | The ~600 lines that define what a black box is. Standard library only. |
| [CLI-Interface/](CLI-Interface/) | The shell behind `python blackbox.py`. Discovery, help, dispatch, `test`. |
| [GUI-Interface/](GUI-Interface/) | React + Vite dashboard, and `bridge/` — its Python half. |
| [blackbox.py](blackbox.py) | The CLI launcher. Sets up the import path so nothing needs installing. |
| [normalize.md](normalize.md) | The prompt that turns existing code into a black box. |

Neither front end knows what a cube is. No box knows what argv or HTTP is. The
contract is the entire conversation between them — which is the point, and also why
both front ends are cheap to throw away and rewrite when we get bored of them.

---

## Things worth knowing

- **A crashing panel is contained.** Each tab has its own error boundary; a broken box
  shows a message in its own tab and the rest of the app carries on.
- **A broken box doesn't break the CLI either.** Discovery reports the failure as a
  warning and lists everything else.
- **`ValueError` means "your fault", anything else means "my bug".** Raise
  `ValueError` (or a subclass) from your core for bad input and you get a clean
  one-line message. A `TypeError` gets reported as a bug in your box, which is
  usually correct.
- **Unknown flags are rejected, not ignored.** `--movs 8` tells you it meant
  `--moves`, rather than silently doing nothing.
- **Colour tokens, not hex.** Panels use `--bb-*` custom properties from
  [GUI-Interface/src/styles.css](GUI-Interface/src/styles.css) and get dark mode for
  free.
- **`BLACKBOX_DIR`** points both front ends at a different folder of boxes, if you
  ever want a scratch pile.

---

Now go build something. Add yourself to the table on your way past.
