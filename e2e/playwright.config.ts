/** Starts the product with stubs of GitHub and the model, and opens its pages in Chromium. README.md, "Tests". */
import { defineConfig, devices } from '@playwright/test'
import { randomBytes } from 'node:crypto'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

const port = 8917 // not the one of a development server
const developer = process.env.E2E_BASE_URL
// The server accepts a change only from this address, so it must not be `localhost`.
const address = developer ?? `http://127.0.0.1:${port}`

// The first process makes these values, and the processes of the tests get them in their environment. A server that was
// started by hand needs the same ones.
process.env.E2E_PASSWORD ??= randomBytes(18).toString('base64url')
if (!process.env.E2E_REVIEWER_FOLDER) {
  const folder = mkdtempSync(join(tmpdir(), 'e2e-reviewer-'))
  process.env.E2E_REVIEWER_FOLDER = folder
  process.on('exit', () => rmSync(folder, { recursive: true, force: true })) // the server has stopped before
}

export default defineConfig({
  testDir: '.',
  retries: 0,
  forbidOnly: true,
  timeout: 60_000,
  expect: { timeout: 15_000 }, // the queue refreshes every 5 seconds
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  use: { baseURL: address, trace: 'retain-on-failure', screenshot: 'only-on-failure' },
  webServer: developer ? undefined : {
    // `exec`: the signal at the end reaches the product itself, which then stops all its parts.
    command: 'npm --prefix apps/web run build && exec uv run python apps/api/dev.py --empty'
      + ` --port ${port} --account e2e --reviewer-folder "$E2E_REVIEWER_FOLDER"`,
    cwd: '..',
    env: { DEV_PASSWORD: process.env.E2E_PASSWORD },
    url: `${address}/health`,
    reuseExistingServer: true,
    timeout: 120_000,
    gracefulShutdown: { signal: 'SIGTERM', timeout: 30_000 },
  },
})
