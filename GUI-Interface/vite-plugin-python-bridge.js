/**
 * Runs the Python bridge alongside the dev server.
 *
 * Without this you'd need two terminals and a habit of remembering. With it,
 * `npm run gui` starts Vite, starts the bridge, proxies `/api` to it, and restarts
 * it when you edit a black box -- so Python changes feel as immediate as the
 * JavaScript ones.
 *
 * Finding an interpreter is the fiddly part on Windows, where a bare `python` is
 * often the Microsoft Store stub that exits non-zero and helpfully suggests you
 * install Python. So we probe candidates with `--version` and only accept one that
 * actually answers.
 */

import { spawn, spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import path from 'node:path';

/** Set PYTHON to override, e.g. to point at a virtualenv. */
function findPython() {
  const candidates = process.env.PYTHON
    ? [process.env.PYTHON]
    : process.platform === 'win32'
      ? ['python', 'py', 'python3']
      : ['python3', 'python'];

  for (const candidate of candidates) {
    const probe = spawnSync(candidate, ['--version'], { encoding: 'utf8' });
    const output = `${probe.stdout ?? ''}${probe.stderr ?? ''}`;
    const version = output.match(/Python (\d+)\.(\d+)/);
    if (probe.status !== 0 || !version) continue;

    const [, major, minor] = version.map(Number);
    if (major < 3 || (major === 3 && minor < 10)) {
      return { error: `${candidate} is Python ${major}.${minor}; this needs 3.10 or newer` };
    }
    return { command: candidate, version: `${major}.${minor}` };
  }

  return {
    error:
      'no usable Python found. Install Python 3.10+, or set PYTHON to its path ' +
      '(e.g. PYTHON=.venv/bin/python npm run gui)',
  };
}

/**
 * @param {object} options
 * @param {string} options.repoRoot
 * @param {number} [options.port] port for the bridge (not the dev server)
 */
export default function pythonBridge({ repoRoot, port = 8787 }) {
  const script = path.join(repoRoot, 'GUI-Interface', 'bridge', 'serve.py');
  let child = null;
  let python = null;
  let restarting = null;

  function start(logger) {
    if (!existsSync(script)) {
      logger.error(`[bridge] missing ${path.relative(repoRoot, script)}`);
      return;
    }

    // -u so the bridge's own output isn't stuck in a pipe buffer.
    child = spawn(python.command, ['-u', script, '--port', String(port)], {
      cwd: repoRoot,
      stdio: ['ignore', 'inherit', 'inherit'],
    });

    child.on('error', (error) => logger.error(`[bridge] could not start: ${error.message}`));
    child.on('exit', (code, signal) => {
      const stopped = child === null; // we killed it on purpose
      child = null;
      if (!stopped && code !== 0 && signal === null) {
        logger.error(`[bridge] exited with code ${code}. Fix the error above and save again.`);
      }
    });
  }

  function stop() {
    const running = child;
    child = null;
    if (running) running.kill();
  }

  // A spawned process does not die with its parent on Windows, and Ctrl-C in the
  // dev server should not leave a Python server holding port 8787.
  let hooked = false;
  function hookProcessExit() {
    if (hooked) return;
    hooked = true;
    process.once('exit', stop);
    for (const signal of ['SIGINT', 'SIGTERM', 'SIGHUP']) {
      process.once(signal, () => {
        stop();
        process.exit(0);
      });
    }
  }

  return {
    name: 'blackbox:python-bridge',
    apply: 'serve',

    configureServer(server) {
      python = findPython();
      if (python.error) {
        server.config.logger.error(`[bridge] ${python.error}`);
        server.config.logger.warn('[bridge] the dashboard will load but every panel will fail');
        return;
      }
      server.config.logger.info(`[bridge] python ${python.version} on port ${port}`);
      hookProcessExit();
      start(server.config.logger);

      // Python has no HMR, so a change to a box means a fresh interpreter. Debounced,
      // because saving several files at once should cost one restart, not five.
      const watched = path.join(repoRoot, 'Blackboxes');
      server.watcher.add([watched, path.join(repoRoot, 'Contract')]);
      server.watcher.on('all', (_event, file) => {
        if (!file.endsWith('.py')) return;
        if (!file.startsWith(watched) && !file.startsWith(path.join(repoRoot, 'Contract'))) return;

        clearTimeout(restarting);
        restarting = setTimeout(() => {
          server.config.logger.info(
            `[bridge] ${path.relative(repoRoot, file)} changed, restarting`
          );
          stop();
          start(server.config.logger);
          // Tell the browser to refetch the catalogue: an action may have appeared.
          server.ws?.send({ type: 'full-reload' });
        }, 120);
      });

      server.httpServer?.once('close', stop);
    },

    closeBundle: stop,
    buildEnd: stop,
  };
}

/** Exported so the config can reuse the same default. */
export const BRIDGE_PORT = 8787;
