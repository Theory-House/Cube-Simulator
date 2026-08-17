/**
 * The left rail: one entry per black box.
 *
 * Every box that loaded is clickable, because every box gets at least an AutoPanel.
 * The badge shows how many actions it declares, which is a decent proxy for how far
 * along somebody is.
 */

import { customPanelFor } from '../panelRegistry.js';

export default function Sidebar({ blackboxes, selectedId, onSelect }) {
  return (
    <nav className="sidebar" aria-label="Black boxes">
      <header className="sidebar__header">
        <h1>Black Boxes</h1>
        <p>{blackboxes.length} in the repo</p>
      </header>

      <ul className="sidebar__list">
        {blackboxes.map((box) => (
          <li key={box.id}>
            <button
              type="button"
              className="sidebar__item"
              aria-current={box.id === selectedId ? 'page' : undefined}
              onClick={() => onSelect(box.id)}
              title={box.description}
            >
              <span className="sidebar__icon" aria-hidden="true">{box.icon || '◇'}</span>
              <span className="sidebar__text">
                <span className="sidebar__name">{box.name}</span>
                <span className="sidebar__author">
                  @{box.author} · {box.actions.length} action
                  {box.actions.length === 1 ? '' : 's'}
                  {customPanelFor(box.id) ? '' : ' · auto'}
                </span>
              </span>
            </button>
          </li>
        ))}
      </ul>

      <footer className="sidebar__footer">
        <p>
          Adding one? Copy <code>Blackboxes/_template</code> and save — no registry to
          edit.
        </p>
      </footer>
    </nav>
  );
}
