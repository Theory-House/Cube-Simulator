# Rubik's State Graph

**States are nodes. Moves are edges. The graph has 43,252,003,274,489,856,000 nodes,
so you get to see a ball of it at a time.**

```bash
python blackbox.py rubiks-state-graph explore --depth 2
python blackbox.py rubiks-state-graph explore R U R\' --depth 6 --faces UR
python blackbox.py rubiks-state-graph path solved "R U R' U'"
python blackbox.py rubiks-state-graph neighbours R --faces UR
```

Pick a state, pick a depth, and the box expands every state reachable within that
many moves and lays it out as concentric rings — so **distance from the state you
picked is literally the radius**. You can't hold the graph, but you can walk it,
one ball at a time.

## Navigating is turning the cube

The panel is built on one observation: **re-centring the graph on a neighbour is
the same thing as making a move.** So there is no separate idea of navigation —
you turn faces, and the graph follows.

- **Type it.** <kbd>U</kbd> <kbd>R</kbd> <kbd>F</kbd> <kbd>D</kbd> <kbd>L</kbd>
  <kbd>B</kbd> turn a face, <kbd>shift</kbd> reverses, <kbd>alt</kbd> doubles,
  <kbd>backspace</kbd> undoes. Type `R U R' U'` as fast as you like — each move
  costs a round trip to Python, so anything faster than that queues up and shows
  as a dashed token rather than being dropped.
- **Click it.** The pad above the graph has a button per available turn. Rest on
  one and it draws a line to the state it leads to.
- **The rim is the move set.** The states one move out *are* the moves available,
  so they're labelled around the edge. Because the layout gives each move's
  subtree its own wedge, a rim label names that whole sector: everything under
  `R` is somewhere you get to by starting with R.
- **The strip is your walk**, in cube notation. Click any move in it to rewind
  there; hovering shows what rewinding would throw away.

The face letters above each pair of buttons are toggles — switch a face off and
it stops being part of the graph, which is the main way to keep the ball small
enough to see.

## How to read the picture

- **Rings are distance.** Ring *n* holds every state exactly *n* moves from the
  centre. The blue ramp says the same thing again, so the picture survives being
  printed, resized, or read by someone who can't separate five steps of one hue.
- **Faint wide strokes are the interesting ones.** A *tree* edge is how the search
  first reached a state. A *cross* edge is a **second** route to a state you'd
  already found — which is to say, two different move sequences that do the same
  thing. Every cross edge on screen is a small identity in the cube group.
- **Edges are not coloured by which face turned**, deliberately. Six hues on
  hairlines, any two of which can end up side by side, cannot be made
  colourblind-safe; and a face has to keep its colour when you toggle another one
  off, so shrinking to a safe three isn't available either. Point at a node
  instead and its whole route home lights up.

The panel holds no cube logic, and doesn't need any: `explore` already reports
each state's move, its facelets and its parent, so the pad, the keyboard, the rim
labels and the rewindable history are all the same operation — *walk to that
node* — reading data Python already sent.

## Why it stays small enough to draw

Everything here is one number: the branching factor. Six faces, quarter turns:

| depth | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| quarter turns (12 moves) | 1 | 13 | 127 | 1,195 | 11,206 | 105,046 |
| face turns (18 moves) | 1 | 19 | 262 | 3,502 | 46,741 | — |
| half turns only (6 moves) | 1 | 7 | 34 | 154 | 673 | 2,605 |
| ⟨U, R⟩ quarter turns (4 moves) | 1 | 5 | 15 | 39 | 97 | 237 |

The top two rows are the published sphere sizes of the cube group, and the tests
assert them — if a move table were wrong they'd drift immediately. The bottom two
are what this box computes.

So the real control isn't depth, it's **which faces may turn**. Six faces are
drawable to depth 3. Two faces stay drawable to depth 8 (3,361 states), and the
two-generator subgroup ⟨U, R⟩ — 73,483,200 states of the full group — is where the
structure is actually legible.

## The actions

| | |
|---|---|
| `explore [origin…]` | the ball, its edges, and where to draw them |
| `neighbours [origin…]` | the 4–18 states one move away |
| `path <start> <goal>` | a shortest move sequence between two states |

Every argument that names a state accepts **any** of three forms — a move sequence
(`R U R'`), a 54-character facelet string, or the word `solved`. That's one
function, `state_from`, and it's the reason the same action serves someone typing
moves into a terminal and a click handler in the browser handing back the facelets
of the node you clicked.

`path` is **not a solver**. It's bidirectional breadth-first search, optimal but
capped at `--max-depth` moves, and eight quarter turns is about where a laptop
stops being amused. A real solver is a different black box and a good one to build.

## What's inside

| File | |
|---|---|
| `rubiks_state_graph/cube.py` | what a state is, and what a move does to it |
| `rubiks_state_graph/graph.py` | the ball, its edges, and routes between two states |
| `rubiks_state_graph/layout.py` | where to draw each node |
| `blackbox.py` | the manifest. Glue only — no cube logic |
| `panel/` | the dashboard view. Rendering only — no cube logic either |

### The move tables are derived, not typed in

This is the one part worth reading. Hand-writing six 20-facelet permutations is a
reliable way to get exactly one sticker wrong, in a way that no casual test
notices and every graph then silently inherits — every count in the table above
would be plausible and false.

So `cube.py` gives each of the 54 facelets its actual position in space and the
direction it faces, defines a turn as an honest 90° rotation about that face's
axis, and asks where each sticker landed. The tests then pin it from two
directions: the derived geometry is checked against the published corner and edge
facelet tables, and the resulting moves are checked against facts that only hold
if all six are exactly right — every quarter turn has order 4 and moves exactly 20
facelets, opposite faces commute and adjacent ones don't, `(R U R' U')` has order
6, `R U` has order 105, and the ball sizes come out at 13 / 127 / 1195.

One more that earns its keep: **in the quarter-turn metric the graph is
bipartite**, because every quarter turn flips the parity of the corner
permutation. So no two states at the same distance from the centre can be one move
apart, and a lateral edge in that mode means a move table is broken. Switch to
face turns and lateral edges appear immediately, because a half turn preserves
parity.

## What I'd do next

- **Canvas or WebGL past ~4,000 nodes.** SVG is the right call at 1,200 and the
  wrong one at 50,000. The Python side already caps this with `--max-nodes`.
- **Quotient the graph by symmetry.** The cube has 48 symmetries; collapsing states
  into their orbits would shrink every ball by nearly that factor and make depth 5
  drawable. Nodes stop being states and start being cosets, which is a more honest
  picture of the group anyway.
- **Edge bundling**, so the cross edges read as flows rather than fog.
- **Animate a solve as a walk.** Feed a solver's move sequence in and watch the
  path traverse the ball. Needs a solver, which needs someone to build one.
- **A second layout: shells by *distance to solved* rather than to the centre.**
  Same graph, completely different question — you'd see the ball's relationship to
  the one state everybody cares about.

## Running it on its own

`pip install -e Blackboxes/rubiks-state-graph` gives you the core with no
contract, no CLI and no dashboard attached:

```python
from rubiks_state_graph import ball, radial, shortest_path, state_from

around = ball(state_from("R U R'"), depth=5, faces="UR")
points = radial(around.nodes)
print(len(around.nodes), around.shells)
```
