import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './tests/browser',
  fullyParallel: false,
  reporter: 'list',
  use: {
    baseURL: 'http://127.0.0.1:8787',
    browserName: 'chromium',
    headless: true,
    serviceWorkers: 'block',
  },
  webServer: {
    command: 'npm run dev:worker',
    url: 'http://127.0.0.1:8787',
    reuseExistingServer: !process.env.CI,
    timeout: 30_000,
  },
});
