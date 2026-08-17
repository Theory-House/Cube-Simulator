/**
 * The browser's half of the bridge.
 *
 * Everything the dashboard knows about a black box came through here. Panels never
 * fetch directly -- they get a `call` function from PanelHost, which is bound to
 * their own box, so a panel cannot accidentally invoke somebody else's action.
 */

/** Thrown for anything the bridge rejected. `kind` says whose fault it was. */
export class BridgeError extends Error {
  /**
   * @param {string} message
   * @param {object} [detail]
   * @param {'user'|'bug'|'transport'} [detail.kind]
   * @param {number} [detail.status]
   */
  constructor(message, { kind = 'transport', status = 0 } = {}) {
    super(message);
    this.name = 'BridgeError';
    this.kind = kind;
    this.status = status;
  }
}

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(path, options);
  } catch (cause) {
    throw new BridgeError(
      'Cannot reach the Python bridge. Is `npm run gui` still running?',
      { kind: 'transport' }
    );
  }

  let payload;
  try {
    payload = await response.json();
  } catch {
    throw new BridgeError(`Bridge returned ${response.status} with a non-JSON body`, {
      kind: 'transport',
      status: response.status,
    });
  }

  if (!response.ok || payload.ok === false) {
    throw new BridgeError(payload.error ?? `Bridge returned ${response.status}`, {
      kind: payload.kind ?? 'transport',
      status: response.status,
    });
  }

  return payload;
}

/**
 * Every black box the bridge found, with the actions each one declares.
 *
 * Retried a few times: on `npm run gui` the browser often opens before the Python
 * process has finished importing, and a blank error screen for half a second is a
 * bad first impression.
 *
 * @param {object} [options]
 * @param {number} [options.attempts]
 * @returns {Promise<{blackboxes: object[], failures: object[], contractVersion: string}>}
 */
export async function fetchCatalogue({ attempts = 6 } = {}) {
  for (let attempt = 1; ; attempt += 1) {
    try {
      const payload = await request('/api/blackboxes');
      return {
        blackboxes: payload.blackboxes ?? [],
        failures: payload.failures ?? [],
        contractVersion: payload.contractVersion ?? 'unknown',
      };
    } catch (error) {
      if (attempt >= attempts || error.kind !== 'transport') throw error;
      await new Promise((resolve) => setTimeout(resolve, attempt * 250));
    }
  }
}

/**
 * Run one action.
 *
 * @param {string} blackboxId
 * @param {string} actionName
 * @param {object} [payload]
 * @param {unknown[]} [payload.args] positional arguments
 * @param {Record<string, unknown>} [payload.options] named options
 * @returns {Promise<{data: unknown, text: string|null}>}
 */
export async function callAction(blackboxId, actionName, { args = [], options = {} } = {}) {
  const path = `/api/blackboxes/${encodeURIComponent(blackboxId)}/actions/${encodeURIComponent(actionName)}`;
  const payload = await request(path, {
    method: 'POST',
    // application/json is deliberate: it forces a preflight for cross-origin
    // callers, which the bridge does not answer.
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ args, options }),
  });
  return { data: payload.data, text: payload.text ?? null };
}

/**
 * Bind `callAction` to one box, so a panel can only reach its own actions.
 * @param {string} blackboxId
 */
export function callerFor(blackboxId) {
  return (actionName, payload) => callAction(blackboxId, actionName, payload);
}
