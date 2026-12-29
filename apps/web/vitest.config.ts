import react from '@vitejs/plugin-react'
import { playwright } from '@vitest/browser-playwright'
import { msw } from 'msw/vite'
import { defineConfig } from 'vitest/config'

const inBrowser = 'src/**/*.browser.test.tsx'

export default defineConfig({
  plugins: [react(), msw()],
  publicDir: false,
  test: {
    setupFiles: 'src/test/setup.ts',
    testTimeout: 20_000, // the first page of a file takes more than the usual 5 seconds on a busy computer
    projects: [
      {
        extends: true,
        test: {
          name: 'jsdom',
          environment: 'jsdom',
          env: { TZ: 'Asia/Dubai' }, // UTC+4: a page that shows a time in the time zone of the device fails
          include: ['src/**/*.test.{ts,tsx}'],
          exclude: [inBrowser],
        },
      },
      {
        extends: true,
        test: {
          name: 'chromium',
          include: [inBrowser],
          browser: {
            enabled: true,
            headless: true,
            provider: playwright(),
            instances: [{ browser: 'chromium' }],
            screenshotFailures: false,
          },
        },
      },
    ],
  },
})
