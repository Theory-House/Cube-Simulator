/**
 * OPTIONAL. Delete this folder and you still get a working tab -- the dashboard
 * generates a form from your action declarations. Keep it when you want a real view
 * of your thing: a diagram, a chart, a grid, an animation.
 *
 * Props come from PanelHost:
 *   `blackbox` -- your manifest, as JSON (id, name, actions and their parameters)
 *   `call(actionName, {args, options})` -- bound to your box, returns {data, text}
 *
 * The rules that matter:
 *   1. No logic here. `call` your Python and render what comes back. If you find
 *      yourself reimplementing your core in JavaScript, stop.
 *   2. Prefix every CSS class with your slug -- all panels share one document.
 *   3. Use the `--bb-*` colour tokens, never hard-coded colours, so you get dark
 *      mode for free.
 *   4. Catch errors and show the message. The dashboard has a per-panel error
 *      boundary as a backstop, but a caught error reads far better.
 */

import { useCallback, useEffect, useState } from 'react';
import './panel.css';

export default function TemplatePanel({ call }) {
  const [start, setStart] = useState('27');
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  const run = useCallback(
    async (value) => {
      setError(null);
      try {
        // Positional arguments go in `args`, flags in `options`.
        const { data } = await call('run', { args: [value] });
        setResult(data);
      } catch (problem) {
        setResult(null);
        setError(problem.message);
      }
    },
    [call]
  );

  useEffect(() => {
    run(start);
  }, [run, start]);

  return (
    <div className="template-panel">
      <label className="template-panel__field">
        <span>Starting number</span>
        <input
          type="number"
          min="1"
          value={start}
          onChange={(event) => setStart(event.target.value)}
        />
      </label>

      {error ? <p className="template-panel__error">{error}</p> : null}

      {result ? (
        <>
          <dl className="template-panel__stats">
            <div>
              <dt>Steps</dt>
              <dd>{result.steps}</dd>
            </div>
            <div>
              <dt>Peak</dt>
              <dd>{result.peak.toLocaleString()}</dd>
            </div>
          </dl>

          <div className="template-panel__chart" role="img" aria-label={`${result.steps} steps`}>
            {result.sequence.map((value, index) => (
              <span
                key={index}
                style={{ height: `${(value / result.peak) * 100}%` }}
                title={`step ${index}: ${value}`}
              />
            ))}
          </div>

          <p className="template-panel__sequence">{result.sequence.join(' → ')}</p>
        </>
      ) : null}
    </div>
  );
}
