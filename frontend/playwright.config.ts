// End-to-end tests: a real browser against the running local stack (docs/11 UI-D11,
// the requirements checklist's B-8). Start the stack first (`docker compose up --build -d`
// at the repository's root), then `npm run e2e` here. See e2e/README.md.

import { defineConfig, devices } from '@playwright/test'
import { env } from './e2e/support/env'

export default defineConfig({
  testDir: './e2e',
  // The tests share one database (demo pharmacies and their stock): one at a time.
  workers: 1,
  fullyParallel: false,
  // The worker sends emails and runs its clock check every few seconds.
  timeout: 90_000,
  expect: { timeout: 15_000 },
  retries: 0,
  reporter: [['list'], ['html', { open: 'never', outputFolder: 'e2e-report' }]],
  outputDir: 'e2e-results',
  use: {
    baseURL: env.webUrl,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    // A browser already on the computer ("msedge", "chrome") instead of downloading one.
    channel: process.env.E2E_BROWSER_CHANNEL || undefined,
  },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'] } },
    { name: 'phone', use: { ...devices['Pixel 7'] }, grep: /@phone/ },
  ],
})
