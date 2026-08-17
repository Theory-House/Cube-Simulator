import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

import pythonBridge, { BRIDGE_PORT } from './vite-plugin-python-bridge.js';

/** This app's folder, and the repo root one level up from it. */
const appRoot = fileURLToPath(new URL('.', import.meta.url));
const repoRoot = fileURLToPath(new URL('..', import.meta.url));

export default defineConfig({
  // Pinned to this file's directory so `npx vite` works from anywhere in the repo.
  root: appRoot,

  plugins: [react(), pythonBridge({ repoRoot, port: BRIDGE_PORT })],

  server: {
    port: 5173,
    open: true,
    // Same origin for the browser: no CORS, and the bridge stays on loopback.
    proxy: {
      '/api': { target: `http://127.0.0.1:${BRIDGE_PORT}`, changeOrigin: true },
    },
    fs: {
      // Custom panels live in Blackboxes/, outside this app's folder, and are pulled
      // in by glob -- so the dev server has to be allowed to read the repo root.
      allow: [repoRoot],
    },
  },

  build: {
    outDir: 'dist',
    sourcemap: true,
  },
});
