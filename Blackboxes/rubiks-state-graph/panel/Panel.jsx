/**
 * A ball of cube states, drawn as rings, navigated by turning faces.
 *
 * The whole panel rests on one observation: **re-centring the graph on a
 * neighbour is the same thing as making a move.** The states one move from the
 * centre are exactly the moves available, and the `explore` response already
 * carries each one's move name and its facelets. So the move pad, the keyboard,
 * the labels on the inner ring and the history strip are all the same operation
 * -- "walk to that node" -- and none of them needs a line of cube logic here.
 * Python stays the only thing that knows what a turn does.
 *
 * That also means the pad reflects the settings for free: turn F off, or switch
 * to quarter turns, and the buttons that vanish are the ones Python stopped
 * sending.
 *
 * Two encoding decisions worth the comment:
 *
 *  1. **Colour means distance, and so does radius.** The rings already say how
 *     far a state is from the centre; the blue ramp says it again. Redundant on
 *     purpose -- it survives being printed, resized, or read by somebody who
 *     can't separate the ramp steps.
 *  2. **Edges are not coloured by which face turned.** Six categorical hues on
 *     hairlines, any two of which can end up adjacent, is exactly the case that
 *     can't be made colourblind-safe; and a face has to keep its colour when you
 *     toggle another off, so shrinking to a safe three isn't available either.
 *     Tree and cross edges are separated by weight instead.
 *
 * With a thousand-odd nodes on screen, hover is nearest-point rather than
 * per-circle: no dot is big enough to land on deliberately.
 */

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import './panel.css';

const FACES = 'URFDLB';
const SOLVED = [...FACES].map((face) => face.repeat(9)).join('');

/** The three metrics the box offers, in the words a person would use for them. */
const METRICS = {
  quarter: 'a quarter turn',
  half: 'any face turn',
  square: 'a half turn only',
};

/** How many steps the depth ramp has. Five is what one blue can carry while
 *  keeping visible gaps between the steps and staying readable against the
 *  surface, so a deeper ball spreads the same five across its rings rather than
 *  inventing a sixth. */
const RAMP = 5;

export default function StateGraphPanel({ call }) {
  // Where we are, as the walk that got us here. Entry 0 holds whatever was typed
  // into "start from" (Python resolves it); every later entry is a move and the
  // facelets that move produced, both read straight off the previous response.
  const [journey, setJourney] = useState([{ move: null, state: 'solved' }]);
  const [typed, setTyped] = useState('solved');

  const [depth, setDepth] = useState(3);
  const [faces, setFaces] = useState(FACES);
  const [metric, setMetric] = useState('quarter');

  const [graph, setGraph] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const [hovered, setHovered] = useState(null);
  const [pinned, setPinned] = useState(null);
  const [aimed, setAimed] = useState(null); // the move the pointer is resting on
  const [flight, setFlight] = useState(null);
  const [queue, setQueue] = useState([]); // moves asked for faster than they can be made

  const svgRef = useRef(null);
  const here = journey[journey.length - 1].state;

  useEffect(() => {
    let live = true;
    setBusy(true);
    (async () => {
      try {
        const { data } = await call('explore', {
          args: [here],
          options: { depth, faces, metric },
        });
        if (!live) return;
        setGraph(data);
        setError(null);
      } catch (problem) {
        if (!live) return;
        setError(problem.message);
      } finally {
        if (!live) return;
        setBusy(false);
        setFlight(null);
      }
    })();
    return () => {
      live = false;
    };
  }, [call, here, depth, faces, metric]);

  // Typing is the one control that shouldn't fire a request per keystroke.
  useEffect(() => {
    const timer = setTimeout(() => {
      setJourney((walk) => (walk.length === 1 && walk[0].state === typed ? walk : [{ move: null, state: typed }]));
    }, 350);
    return () => clearTimeout(timer);
  }, [typed]);

  const showing = pinned ?? hovered;
  const node = graph && showing !== null ? graph.nodes[showing] : null;

  /** move name -> the state it leads to. The inner ring, indexed. */
  const reachable = useMemo(() => {
    const found = new Map();
    for (const one of graph?.nodes ?? []) {
      if (one.depth === 1) found.set(one.move, one);
    }
    return found;
  }, [graph]);

  const strokes = useMemo(() => edgePaths(graph), [graph]);
  const radii = useMemo(() => ringRadii(graph), [graph]);
  const route = useMemo(() => routeHome(graph, showing), [graph, showing]);

  /** Walk to a node: the moves that got there join the history, and the graph
   *  slides it into the middle. Every step of the path is already in hand, so
   *  the history stays rewindable move by move. */
  const walkTo = useCallback(
    (id) => {
      if (!graph || busy) return;
      const steps = [];
      for (let step = id; graph.nodes[step].parent !== null; step = graph.nodes[step].parent) {
        steps.unshift({ move: graph.nodes[step].move, state: graph.nodes[step].facelets });
      }
      if (!steps.length) return;

      setFlight({ x: graph.nodes[id].x, y: -graph.nodes[id].y });
      setJourney((walk) => [...walk, ...steps]);
      setPinned(null);
      setHovered(null);
    },
    [graph, busy]
  );

  // Each move needs the state the last one produced, so moves can only be made
  // one round trip at a time. Rather than dropping anything typed during a
  // round trip -- which makes the cube feel like it's ignoring you -- input
  // queues up and drains a move per graph.
  const turn = useCallback((move) => setQueue((waiting) => [...waiting, move]), []);

  const spent = useRef(null);
  useEffect(() => {
    if (busy || !graph || !queue.length) return;
    if (spent.current === graph.origin) return; // this graph already gave up its move
    spent.current = graph.origin;

    const [next, ...rest] = queue;
    setQueue(rest);
    const target = reachable.get(next);
    if (target) {
      walkTo(target.id);
    } else {
      spent.current = null; // nothing to turn -- let the next one try this graph
    }
  }, [busy, graph, queue, reachable, walkTo]);

  const rewind = useCallback((upto) => {
    setQueue([]); // anything still waiting was aimed at a place we just left
    setJourney((walk) => walk.slice(0, upto + 1));
    setPinned(null);
    setHovered(null);
  }, []);

  // U R F D L B turn a face; shift primes it, alt doubles it, backspace undoes.
  // Physical key codes, so it survives a keyboard that isn't QWERTY.
  useEffect(() => {
    function onKey(event) {
      const tag = event.target?.tagName;
      if (tag === 'INPUT' || tag === 'SELECT' || tag === 'TEXTAREA') return;
      if (event.ctrlKey || event.metaKey) return;

      // Undo takes back what you last asked for, which is whatever is still
      // queued before it is whatever has already happened.
      if (event.key === 'Backspace') {
        event.preventDefault();
        setQueue((waiting) => {
          if (waiting.length) return waiting.slice(0, -1);
          setJourney((walk) => (walk.length > 1 ? walk.slice(0, -1) : walk));
          return waiting;
        });
        return;
      }

      const face = /^Key([URFDLB])$/.exec(event.code)?.[1];
      if (!face) return;
      event.preventDefault();
      turn(`${face}${event.altKey ? '2' : event.shiftKey ? "'" : ''}`);
    }

    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [turn]);

  const nearest = useCallback(
    (event) => {
      if (!graph || !svgRef.current) return;
      const svg = svgRef.current;
      const spot = svg.createSVGPoint();
      spot.x = event.clientX;
      spot.y = event.clientY;
      const { x, y } = spot.matrixTransform(svg.getScreenCTM().inverse());

      let best = null;
      let closest = 0.06 ** 2; // beyond this, the pointer isn't pointing at anything
      for (const candidate of graph.nodes) {
        const away = (candidate.x - x) ** 2 + (-candidate.y - y) ** 2;
        if (away < closest) {
          closest = away;
          best = candidate.id;
        }
      }
      setHovered(best);
    },
    [graph]
  );

  const rings = graph ? graph.shells.length - 1 : 0;
  const lit = aimed !== null ? reachable.get(aimed)?.id : null;

  return (
    <div className="rsg">
      <div className="rsg__pad" role="group" aria-label="Turn a face">
        {[...FACES].map((face) => {
          const turns = (graph?.moves ?? []).filter((move) => move[0] === face);
          return (
            <div className="rsg__pad-face" key={face} data-off={turns.length ? undefined : true}>
              <button
                type="button"
                className="rsg__pad-label"
                aria-pressed={faces.includes(face)}
                title={
                  faces.includes(face) ? `stop turning ${face}` : `let ${face} turn again`
                }
                onClick={() =>
                  setFaces((current) => {
                    const next = [...FACES]
                      .filter((f) => (f === face ? !current.includes(f) : current.includes(f)))
                      .join('');
                    return next || current; // never leave the cube with nothing to turn
                  })
                }
              >
                {face}
              </button>
              <div className="rsg__pad-turns">
                {turns.map((move) => (
                  <button
                    type="button"
                    key={move}
                    className="rsg__move"
                    onPointerEnter={() => setAimed(move)}
                    onPointerLeave={() => setAimed((current) => (current === move ? null : current))}
                    onFocus={() => setAimed(move)}
                    onBlur={() => setAimed((current) => (current === move ? null : current))}
                    onClick={() => turn(move)}
                  >
                    {move.slice(1) === "'" ? `${face}′` : move}
                  </button>
                ))}
              </div>
            </div>
          );
        })}

        <p className="rsg__keys">
          <kbd>U</kbd> <kbd>R</kbd> <kbd>F</kbd> <kbd>D</kbd> <kbd>L</kbd> <kbd>B</kbd> turn a
          face · <kbd>shift</kbd> reverses · <kbd>alt</kbd> doubles ·{' '}
          <kbd>backspace</kbd> undoes
        </p>
      </div>

      <nav className="rsg__journey" aria-label="Where you have been">
        <button
          type="button"
          className="rsg__step rsg__step--root"
          onClick={() => rewind(0)}
          disabled={journey.length === 1}
        >
          {journey[0].state === SOLVED || journey[0].state === 'solved'
            ? 'solved'
            : 'start'}
        </button>
        {journey.slice(1).map((step, index) => (
          <button
            type="button"
            key={index}
            className="rsg__step"
            aria-current={
              index === journey.length - 2 && !queue.length ? 'step' : undefined
            }
            title={`rewind to here (${index + 1} move${index ? 's' : ''} in)`}
            onClick={() => rewind(index + 1)}
          >
            {step.move.endsWith("'") ? `${step.move[0]}′` : step.move}
          </button>
        ))}

        {/* Queued moves show the moment they're asked for, so typing ahead feels
            registered even though each one still costs a round trip. */}
        {queue.map((move, index) => (
          <span className="rsg__step rsg__step--queued" key={`q${index}`}>
            {move.endsWith("'") ? `${move[0]}′` : move}
          </span>
        ))}

        <span className="rsg__journey-count">
          {journey.length - 1} move{journey.length === 2 ? '' : 's'} deep
        </span>
      </nav>

      <details className="rsg__settings">
        <summary>
          depth {depth} · {METRICS[metric]} · {faces.length} face
          {faces.length === 1 ? '' : 's'} turning
        </summary>
        <div className="rsg__settings-body">
          <label className="rsg__field">
            <span>how far out</span>
            <input
              type="number"
              min="1"
              max="9"
              value={depth}
              onChange={(event) => setDepth(Number(event.target.value))}
            />
          </label>

          <label className="rsg__field">
            <span>one move is</span>
            <select value={metric} onChange={(event) => setMetric(event.target.value)}>
              {Object.entries(METRICS).map(([name, label]) => (
                <option key={name} value={name}>
                  {label}
                </option>
              ))}
            </select>
          </label>

          <label className="rsg__field rsg__field--wide">
            <span>start from</span>
            <input
              type="text"
              value={typed}
              spellCheck={false}
              autoComplete="off"
              placeholder="solved, or R U R', or 54 facelets"
              onChange={(event) => setTyped(event.target.value)}
            />
          </label>
        </div>
      </details>

      {error ? <p className="rsg__error">{error}</p> : null}

      <div className="rsg__body">
        <figure className="rsg__plot" data-busy={busy || undefined}>
          <svg
            ref={svgRef}
            viewBox="-1.2 -1.2 2.4 2.4"
            role="img"
            aria-label={
              graph
                ? `${graph.nodes.length} cube states within ${graph.depth} moves of the current one`
                : 'loading'
            }
            onPointerMove={nearest}
            onPointerLeave={() => setHovered(null)}
            onClick={() => setPinned(hovered)}
            onDoubleClick={() => hovered !== null && walkTo(hovered)}
          >
            <g
              key={graph?.origin ?? 'empty'}
              className="rsg__flight"
              style={
                flight
                  ? { transform: `translate(${-flight.x}px, ${-flight.y}px)` }
                  : undefined
              }
            >
              {graph
                ? graph.shells.map((_, ring) =>
                    ring === 0 ? null : (
                      <circle key={ring} className="rsg__ring" cx="0" cy="0" r={ring / rings} />
                    )
                  )
                : null}

              {/* Tree first, so the cross edges that matter sit on top of the fan. */}
              <path className="rsg__edge rsg__edge--tree" d={strokes.tree} />
              <path className="rsg__edge rsg__edge--cross" d={strokes.cross} />
              {route ? <path className="rsg__route" d={route.d} /> : null}

              {graph
                ? byDepth(graph).map(([level, nodes]) => (
                    <g key={level} fill={`var(--rsg-depth-${rampStep(level, rings)})`}>
                      {nodes.map((one) => (
                        <circle key={one.id} cx={one.x} cy={-one.y} r={radii[level]} />
                      ))}
                    </g>
                  ))
                : null}

              {graph ? <circle className="rsg__origin" cx="0" cy="0" r={radii[0] * 2.2} /> : null}

              {/* The inner ring *is* the move pad: one node per move you can
                  make. The labels go outside the rim rather than beside their
                  dot -- put a label among the states and a node landing where
                  the prime mark goes turns U into U'. Out here nothing can
                  collide with them, and they end up saying something better:
                  the layout gives each move's subtree its own wedge, so a label
                  on the rim names the whole sector, not just one dot. */}
              {[...reachable.values()].map((one) => {
                const away = Math.hypot(one.x, one.y) || 1;
                const lx = (one.x / away) * 1.09;
                const ly = (-one.y / away) * 1.09;
                return (
                  <g key={one.id} className="rsg__handle" data-lit={one.id === lit || undefined}>
                    <line className="rsg__handle-stem" x1={one.x} y1={-one.y} x2={lx} y2={ly} />
                    <circle
                      className="rsg__handle-hit"
                      cx={one.x}
                      cy={-one.y}
                      r={0.055}
                      onClick={(event) => {
                        event.stopPropagation();
                        walkTo(one.id);
                      }}
                    />
                    <text
                      className="rsg__handle-label"
                      x={lx}
                      y={ly}
                      dy="0.025"
                      onClick={(event) => {
                        event.stopPropagation();
                        walkTo(one.id);
                      }}
                    >
                      {one.move.endsWith("'") ? `${one.move[0]}′` : one.move}
                    </text>
                  </g>
                );
              })}

              {node ? (
                <circle
                  className="rsg__pin"
                  cx={node.x}
                  cy={-node.y}
                  r={radii[node.depth] * 2.4}
                />
              ) : null}
            </g>
          </svg>

          <figcaption>
            {graph ? (
              <>
                <strong>{graph.nodes.length.toLocaleString()}</strong> states ·{' '}
                <strong>{graph.edges.length.toLocaleString()}</strong> edges ·{' '}
                {graph.moves.length} moves from here
                {graph.closed ? ' · these moves reach nothing else, ever' : null}
              </>
            ) : (
              'building…'
            )}
          </figcaption>
        </figure>

        <aside className="rsg__rail">
          <section>
            <h3>where you are</h3>
            <Net facelets={graph?.origin ?? SOLVED} />
            {graph?.origin === SOLVED ? <p className="rsg__solved">solved</p> : null}
          </section>

          <section>
            <h3>distance from here</h3>
            <table className="rsg__shells">
              <thead>
                <tr>
                  <th scope="col">moves</th>
                  <th scope="col">states</th>
                  <th scope="col" />
                </tr>
              </thead>
              <tbody>
                {(graph?.shells ?? []).map((count, level) => (
                  <tr key={level}>
                    <th scope="row">{level}</th>
                    <td>{count.toLocaleString()}</td>
                    <td>
                      <span
                        className="rsg__swatch"
                        style={{ background: `var(--rsg-depth-${rampStep(level, rings)})` }}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>

          <section>
            <h3>{node && node.depth ? 'that state' : 'point at a state'}</h3>
            {node && node.depth ? (
              <>
                <p className="rsg__route-text">
                  <code>{node.path}</code>
                  <br />
                  {node.depth} move{node.depth === 1 ? '' : 's'} from here
                </p>
                <Net facelets={node.facelets} />
                <button type="button" className="rsg__recentre" onClick={() => walkTo(node.id)}>
                  turn the cube to here
                </button>
              </>
            ) : (
              <p className="rsg__hint">
                Move the pointer over the graph. Click to hold a state still,
                double-click to turn the cube to it.
              </p>
            )}
          </section>
        </aside>
      </div>
    </div>
  );
}

/** The unfolded cube, twelve cells across. The letter is in every cell on
 *  purpose: colour alone is a bad way to publish the only copy of the data. */
function Net({ facelets }) {
  const at = (face, row, column) => facelets[FACES.indexOf(face) * 9 + row * 3 + column];

  const band = (row, order) =>
    [...order].flatMap((face) => [0, 1, 2].map((column) => at(face, row, column)));

  const cells = [];
  for (const row of [0, 1, 2]) cells.push([3, band(row, 'U')]);
  for (const row of [0, 1, 2]) cells.push([0, band(row, 'LFRB')]);
  for (const row of [0, 1, 2]) cells.push([3, band(row, 'D')]);

  return (
    <div className="rsg__net">
      {cells.map(([indent, row], index) => (
        <div className="rsg__net-row" key={index} style={{ marginLeft: `${indent * 0.95}rem` }}>
          {row.map((face, cell) => (
            <span key={cell} className="rsg__facelet" data-face={face}>
              {face}
            </span>
          ))}
        </div>
      ))}
    </div>
  );
}

/** Which ramp step a ring wears. Spread over however many rings there are: a
 *  two-face ball can be eight rings deep, and clamping the outer five to one
 *  colour would throw away the encoding exactly where the states are. */
function rampStep(level, rings) {
  return rings > 0 ? Math.round((level / rings) * (RAMP - 1)) : 0;
}

/** Every edge merged into two path strings -- one DOM node instead of 3,000. */
function edgePaths(graph) {
  if (!graph) return { tree: '', cross: '' };
  const parts = { tree: [], cross: [] };
  for (const edge of graph.edges) {
    const from = graph.nodes[edge.source];
    const to = graph.nodes[edge.target];
    parts[edge.kind].push(`M${from.x} ${-from.y}L${to.x} ${-to.y}`);
  }
  return { tree: parts.tree.join(''), cross: parts.cross.join('') };
}

/** A dot per ring, sized to the room that ring actually has.
 *
 *  The floor matters more than it looks: the outermost ring of a six-face ball
 *  holds a thousand states, and a dot one pixel too wide turns the whole ring
 *  into a solid disc that says nothing. Half the gap, and the same ring reads as
 *  texture you can see the density of. */
function ringRadii(graph) {
  if (!graph) return [];
  const rings = Math.max(graph.shells.length - 1, 1);
  return graph.shells.map((count, level) => {
    const circumference = 2 * Math.PI * (level / rings);
    const room = level === 0 ? 0.05 : (0.6 * circumference) / (2 * count);
    return Math.min(0.018, Math.max(0.0018, room));
  });
}

/** The path from the centre out to one node, as an SVG `d`. */
function routeHome(graph, id) {
  if (!graph || id === null || id === undefined) return null;
  const points = [];
  for (let step = id; step !== null; step = graph.nodes[step].parent) {
    points.push(graph.nodes[step]);
  }
  if (points.length < 2) return null;
  return {
    d: points.map((one, index) => `${index ? 'L' : 'M'}${one.x} ${-one.y}`).join(''),
  };
}

/** Nodes bucketed by ring, so each ring's fill is set once. */
function byDepth(graph) {
  const rings = new Map();
  for (const node of graph.nodes) {
    if (!rings.has(node.depth)) rings.set(node.depth, []);
    rings.get(node.depth).push(node);
  }
  return [...rings.entries()].sort((a, b) => a[0] - b[0]);
}
