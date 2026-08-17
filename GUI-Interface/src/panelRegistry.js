/**
 * Custom React panels, found at build time.
 *
 * A black box gets a working tab for free -- AutoPanel builds one from the action
 * declarations the bridge reports. A `panel/Panel.jsx` is the *upgrade*: drop one in
 * and it takes over the tab.
 *
 * Two discovery mechanisms for one thing may look odd, so: the manifest list comes
 * from Python at runtime (the bridge imports it), and panels are JavaScript that has
 * to be bundled, so they're globbed at build time. They meet on the folder name.
 */

/** Folders starting with `_` are scaffolding, matching the Python side's rule. */
const modules = import.meta.glob(
  ['../../Blackboxes/*/panel/Panel.jsx', '!../../Blackboxes/_*/panel/Panel.jsx'],
  { eager: false }
);

/** slug -> lazy import, e.g. `rubiks-cube-simulator` -> () => import(...) */
export const customPanels = Object.fromEntries(
  Object.entries(modules).map(([path, loader]) => [path.split('/').at(-3), loader])
);

/**
 * @param {string} blackboxId
 * @returns {(() => Promise<{default: Function}>) | undefined}
 */
export function customPanelFor(blackboxId) {
  return customPanels[blackboxId];
}
