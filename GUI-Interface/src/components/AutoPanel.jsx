/**
 * A panel built from an action declaration.
 *
 * This is the reason a contributor can write Python only and still get a usable
 * dashboard tab: the bridge reports each action's parameters, types and defaults,
 * and this renders a form for them. Nobody has to touch React to be in the sidebar.
 *
 * A `panel/Panel.jsx` in the box's folder overrides this entirely -- see
 * `Blackboxes/rubiks-cube-simulator/panel/Panel.jsx` for what that looks like.
 */

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

export default function AutoPanel({ blackbox, call }) {
  const [selectedName, setSelectedName] = useState(blackbox.actions[0]?.name ?? null);
  const [values, setValues] = useState({});
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const action = useMemo(
    () => blackbox.actions.find((candidate) => candidate.name === selectedName) ?? null,
    [blackbox, selectedName]
  );

  // Reset the form whenever the action changes, seeding each field with its default.
  useEffect(() => {
    if (!action) return;
    setValues(Object.fromEntries(action.params.map((param) => [param.name, seed(param)])));
    setResult(null);
    setError(null);
  }, [action]);

  const run = useCallback(
    async (overrides) => {
      if (!action) return;
      const source = overrides ?? values;
      setBusy(true);
      setError(null);
      try {
        setResult(await call(action.name, buildPayload(action, source)));
      } catch (problem) {
        setError(problem);
        setResult(null);
      } finally {
        setBusy(false);
      }
    },
    [action, call, values]
  );

  // Actions with nothing required run on sight, so opening a tab shows something
  // rather than an empty form waiting to be submitted.
  const autoRan = useRef(null);
  useEffect(() => {
    if (!action || autoRan.current === action.name) return;
    autoRan.current = action.name;
    if (!action.params.some((param) => param.required)) {
      run(Object.fromEntries(action.params.map((param) => [param.name, seed(param)])));
    }
  }, [action, run]);

  if (!action) {
    return <p className="auto-panel__empty">This box declares no actions.</p>;
  }

  return (
    <div className="auto-panel">
      <div className="auto-panel__generated">
        Generated from {blackbox.name}&rsquo;s Python declarations. Drop a{' '}
        <code>panel/Panel.jsx</code> in its folder to replace this with your own view.
      </div>

      <nav className="auto-panel__actions" aria-label="Actions">
        {blackbox.actions.map((candidate) => (
          <button
            type="button"
            key={candidate.name}
            className="auto-panel__action"
            aria-pressed={candidate.name === selectedName}
            onClick={() => setSelectedName(candidate.name)}
            title={candidate.description}
          >
            {candidate.name}
          </button>
        ))}
      </nav>

      <form
        className="auto-panel__form"
        onSubmit={(event) => {
          event.preventDefault();
          run();
        }}
      >
        <p className="auto-panel__description">{action.description}</p>

        {action.params.length > 0 ? (
          <div className="auto-panel__fields">
            {action.params.map((param) => (
              <Field
                key={param.name}
                param={param}
                value={values[param.name] ?? seed(param)}
                onChange={(next) => setValues((current) => ({ ...current, [param.name]: next }))}
              />
            ))}
          </div>
        ) : null}

        <div className="auto-panel__submit">
          <button type="submit" disabled={busy}>
            {busy ? 'Running…' : `Run ${action.name}`}
          </button>
          <code className="auto-panel__cli">
            blackbox {blackbox.id} {action.name}
          </code>
        </div>
      </form>

      {error ? (
        <div className="auto-panel__error">
          <strong>{error.kind === 'bug' ? 'That box threw' : 'Nope'}</strong>
          <p>{error.message}</p>
        </div>
      ) : null}

      {result ? <Output result={result} /> : null}
    </div>
  );
}

function Field({ param, value, onChange }) {
  const label = param.variadic ? `${param.cliName}…` : param.cliName;
  const hint = [
    param.positional ? (param.required ? 'required' : 'optional') : `--${param.cliName}`,
    param.help,
  ]
    .filter(Boolean)
    .join(' · ');

  if (param.type === 'bool') {
    return (
      <label className="auto-panel__field auto-panel__field--check">
        <input type="checkbox" checked={Boolean(value)} onChange={(e) => onChange(e.target.checked)} />
        <span>
          {label}
          <em>{hint}</em>
        </span>
      </label>
    );
  }

  const numeric = param.type === 'int' || param.type === 'float';
  return (
    <label className="auto-panel__field">
      <span>
        {label}
        <em>{hint}</em>
      </span>
      <input
        type={numeric ? 'number' : 'text'}
        step={param.type === 'float' ? 'any' : undefined}
        value={value ?? ''}
        spellCheck={false}
        autoComplete="off"
        placeholder={param.variadic ? 'space-separated' : placeholderFor(param)}
        onChange={(event) => onChange(event.target.value)}
      />
    </label>
  );
}

function Output({ result }) {
  const [showJson, setShowJson] = useState(result.text === null);

  return (
    <div className="auto-panel__output">
      <div className="auto-panel__output-head">
        <h3>Result</h3>
        {result.text !== null ? (
          <button type="button" onClick={() => setShowJson((current) => !current)}>
            {showJson ? 'Show text' : 'Show JSON'}
          </button>
        ) : null}
      </div>
      <pre>{showJson ? JSON.stringify(result.data, null, 2) : stripAnsi(result.text)}</pre>
    </div>
  );
}

/** The initial form value for a parameter. */
function seed(param) {
  if (param.type === 'bool') return Boolean(param.default);
  if (param.default === null || param.default === undefined) return '';
  if (Array.isArray(param.default)) return param.default.join(' ');
  return String(param.default);
}

function placeholderFor(param) {
  if (param.optional) return 'leave blank for none';
  return param.type === 'str' ? '' : param.type;
}

/**
 * Turn the form into `{args, options}`.
 *
 * Blank optional fields are omitted rather than sent as empty strings, so Python
 * sees its own default instead of `''`.
 */
function buildPayload(action, values) {
  const args = [];
  for (const param of action.params.filter((candidate) => candidate.positional)) {
    const raw = values[param.name];
    if (param.variadic) {
      args.push(...String(raw ?? '').trim().split(/\s+/).filter(Boolean));
    } else if (raw !== '' && raw !== null && raw !== undefined) {
      args.push(raw);
    }
  }

  const options = {};
  for (const param of action.params.filter((candidate) => !candidate.positional)) {
    const raw = values[param.name];
    if (param.type === 'bool') {
      options[param.name] = Boolean(raw);
    } else if (raw !== '' && raw !== null && raw !== undefined) {
      options[param.name] = raw;
    }
  }

  return { args, options };
}

/** Boxes colour their terminal output; the browser wants it plain. */
function stripAnsi(text) {
  // eslint-disable-next-line no-control-regex
  return String(text ?? '').replace(/\[[0-9;]*m/g, '');
}
