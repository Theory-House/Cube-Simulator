/**
 * The dashboard shell: a sidebar of black boxes and one panel at a time.
 *
 * The list of boxes comes from the Python bridge at runtime, because Python is where
 * the boxes live. The selected tab lives in the URL hash, so
 * `#rubiks-cube-simulator` is a shareable link and a reload keeps you where you
 * were. That's the entire router.
 */

import { useCallback, useEffect, useState } from 'react';

import { fetchCatalogue } from './api.js';
import PanelHost from './components/PanelHost.jsx';
import Sidebar from './components/Sidebar.jsx';

export default function App() {
  const [catalogue, setCatalogue] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [selectedId, setSelectedId] = useState(() => hashId());

  useEffect(() => {
    let live = true;
    fetchCatalogue()
      .then((loaded) => live && setCatalogue(loaded))
      .catch((error) => live && setLoadError(error));
    return () => {
      live = false;
    };
  }, []);

  useEffect(() => {
    const onHashChange = () => setSelectedId(hashId());
    window.addEventListener('hashchange', onHashChange);
    return () => window.removeEventListener('hashchange', onHashChange);
  }, []);

  const select = useCallback((id) => {
    window.location.hash = id;
    setSelectedId(id);
  }, []);

  const blackboxes = catalogue?.blackboxes ?? [];
  const selected =
    blackboxes.find((box) => box.id === selectedId) ?? blackboxes[0] ?? null;

  useEffect(() => {
    document.title = selected ? `${selected.name} · Black Boxes` : 'Black Boxes';
  }, [selected]);

  if (loadError) return <BridgeDown error={loadError} />;
  if (!catalogue) return <p className="boot">Starting the Python bridge…</p>;

  return (
    <div className="app">
      <Sidebar blackboxes={blackboxes} selectedId={selected?.id ?? null} onSelect={select} />

      <main className="content">
        {catalogue.failures.length > 0 ? (
          <ul className="content__failures">
            {catalogue.failures.map(({ directory, message }) => (
              <li key={directory}>
                <code>Blackboxes/{directory}</code> did not load: {message}
              </li>
            ))}
          </ul>
        ) : null}

        {selected ? (
          <>
            <header className="content__header">
              <div>
                <h2>
                  <span aria-hidden="true">{selected.icon || '◇'}</span> {selected.name}
                </h2>
                <p>{selected.description}</p>
              </div>
              <dl className="content__meta">
                <div>
                  <dt>Author</dt>
                  <dd>@{selected.author}</dd>
                </div>
                <div>
                  <dt>Version</dt>
                  <dd>{selected.version}</dd>
                </div>
                <div>
                  <dt>CLI</dt>
                  <dd>
                    <code>{selected.id}</code>
                  </dd>
                </div>
              </dl>
            </header>

            <div className="content__panel">
              <PanelHost blackbox={selected} />
            </div>
          </>
        ) : (
          <EmptyState />
        )}
      </main>
    </div>
  );
}

function hashId() {
  return decodeURIComponent(window.location.hash.replace(/^#/, '')) || null;
}

function BridgeDown({ error }) {
  return (
    <div className="panel-notice panel-notice--error boot">
      <h2>No bridge</h2>
      <p>{error.message}</p>
      <p>
        The dashboard reads the black boxes from a small Python server.{' '}
        <code>npm run gui</code> normally starts it for you; if it couldn&rsquo;t find an
        interpreter, look for a <code>[bridge]</code> line in that terminal.
      </p>
      <pre>python GUI-Interface/bridge/serve.py</pre>
      <button type="button" onClick={() => window.location.reload()}>
        Try again
      </button>
    </div>
  );
}

function EmptyState() {
  return (
    <div className="panel-notice">
      <h2>Nothing here yet</h2>
      <p>
        No black boxes found under <code>Blackboxes/</code>. Copy the template and save
        — the bridge restarts and this page picks it up:
      </p>
      <pre>cp -r Blackboxes/_template Blackboxes/my-thing</pre>
    </div>
  );
}
