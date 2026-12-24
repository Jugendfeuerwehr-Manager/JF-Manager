import { randomBytes } from 'node:crypto'
import { fileURLToPath } from 'node:url'
import { defineConfig, devices } from '@playwright/test'

/**
 * Browser tests against the real application with fictitious demo data (backend/demo.py).
 * Every run gets a new database; nothing of a local development setup is used or changed.
 */
const PYTHON = process.env.E2E_PYTHON ?? 'python'
const API_PORT = 18011
const WEB_PORT = 15273
// Workers load this file again and must find the directory of the running demo.
process.env.E2E_DEMO_DIRECTORY ??= fileURLToPath(new URL(`./e2e/.run/${randomBytes(4).toString('hex')}`, import.meta.url))

export default defineConfig({
  testDir: './e2e',
  outputDir: './test-results',
  // The tests share accounts and one database.
  workers: 1,
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: 0,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: `http://localhost:${WEB_PORT}`,
    locale: 'de-DE',
    timezoneId: 'Europe/Berlin',
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
  projects: [
    { name: 'login', testMatch: /login\.setup\.ts/ },
    { name: 'desktop', testMatch: /\.desktop\.spec\.ts/, dependencies: ['login'], use: { ...devices['Desktop Chrome'], viewport: { width: 1360, height: 900 } } },
    { name: 'phone', testMatch: /\.phone\.spec\.ts/, dependencies: ['login'], use: { ...devices['Pixel 7'] } },
  ],
  webServer: [
    {
      command: `${PYTHON} demo.py --port ${API_PORT} --directory "${process.env.E2E_DEMO_DIRECTORY}"`,
      cwd: '../backend',
      url: `http://127.0.0.1:${API_PORT}/api/v1/`,
      // Migrations and demo data come first.
      timeout: 180_000,
      stdout: 'ignore',
      stderr: 'ignore',
    },
    {
      command: `npx vite --port ${WEB_PORT} --strictPort`,
      url: `http://localhost:${WEB_PORT}`,
      env: { VITE_BACKEND_URL: `http://127.0.0.1:${API_PORT}` },
    },
  ],
})
