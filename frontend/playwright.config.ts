import { mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { defineConfig } from '@playwright/test'

/*
 * End-to-end tests drive the built interface served by the real API, in the Edge
 * browser that ships with Windows (no browser download).  Run `npm run build`
 * first; then `npm run e2e`.
 */
const port = 8123
const python = process.platform === 'win32' ? '..\\.venv\\Scripts\\python.exe' : '../.venv/bin/python'

export default defineConfig({
  testDir: 'e2e',
  timeout: 180_000,
  expect: { timeout: 45_000 },
  workers: 1,
  reporter: [['list']],
  use: {
    baseURL: `http://localhost:${port}`,
    channel: process.env.RE_E2E_CHANNEL ?? 'msedge',
    viewport: { width: 1440, height: 900 },
    colorScheme: 'dark',
    screenshot: 'only-on-failure',
  },
  webServer: {
    command: `${python} -m uvicorn app.main:create_app --factory --app-dir ../backend --port ${port}`,
    url: `http://localhost:${port}/api/health`,
    reuseExistingServer: false,
    // A throwaway data folder, so tests never touch your saved work.
    env: { RE_DATA_DIR: mkdtempSync(join(tmpdir(), 'reality-engine-e2e-')) },
    timeout: 120_000,
  },
})
