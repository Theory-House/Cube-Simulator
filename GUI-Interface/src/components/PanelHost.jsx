/**
 * Loads and renders one black box's panel.
 *
 * Three jobs, all about keeping n boxes from interfering with each other:
 *
 *  - **Choosing a panel.** A custom `panel/Panel.jsx` if the box has one, otherwise
 *    AutoPanel built from its Python action declarations.
 *  - **Lazy loading.** A custom panel's code is fetched the first time its tab is
 *    opened. Ten boxes should not cost ten bundles up front.
 *  - **Containment.** An error boundary per panel means somebody's half-written
 *    branch shows a message inside its own tab instead of blanking the app.
 *
 * The `key` on the boundary is the box id, so switching tabs resets a crashed panel
 * rather than leaving it stuck in its error state.
 */

import { Component, Suspense, lazy, useMemo } from 'react';

import { callerFor } from '../api.js';
import { customPanelFor } from '../panelRegistry.js';
import AutoPanel from './AutoPanel.jsx';

/** One lazy component per box, cached so switching tabs doesn't refetch. */
const cache = new Map();

function customPanel(blackboxId) {
  if (!cache.has(blackboxId)) {
    cache.set(blackboxId, lazy(customPanelFor(blackboxId)));
  }
  return cache.get(blackboxId);
}

export default function PanelHost({ blackbox }) {
  const call = useMemo(() => callerFor(blackbox.id), [blackbox.id]);
  const Panel = useMemo(
    () => (customPanelFor(blackbox.id) ? customPanel(blackbox.id) : null),
    [blackbox.id]
  );

  return (
    <PanelBoundary key={blackbox.id} blackbox={blackbox}>
      {Panel ? (
        <Suspense fallback={<p className="panel-loading">Loading {blackbox.name}…</p>}>
          <Panel blackbox={blackbox} call={call} />
        </Suspense>
      ) : (
        <AutoPanel blackbox={blackbox} call={call} />
      )}
    </PanelBoundary>
  );
}

class PanelBoundary extends Component {
  state = { error: null };

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error, info) {
    // Leave a real trace in the console -- the on-screen message is a summary.
    console.error(`[${this.props.blackbox.id}] panel crashed`, error, info);
  }

  render() {
    const { error } = this.state;
    if (!error) return this.props.children;

    return (
      <div className="panel-notice panel-notice--error">
        <h2>{this.props.blackbox.name}&rsquo;s panel threw</h2>
        <pre>{error.message}</pre>
        <p>
          Full stack is in the browser console. Poke{' '}
          <strong>@{this.props.blackbox.author}</strong>, or fix it — every other tab
          still works.
        </p>
        <button type="button" onClick={() => this.setState({ error: null })}>
          Try again
        </button>
      </div>
    );
  }
}
