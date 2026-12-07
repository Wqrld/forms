import { defineConfig, devices } from "@playwright/test";

const PORT = process.env.PORT || 8700;

const baseURL = `http://localhost:${PORT}`;

/**
 * See https://playwright.dev/docs/test-configuration.
 */
export default defineConfig({
  // Timeout per test
  timeout: 90 * 1000,
  expect: { timeout: 15 * 1000 },
  testDir: "./__tests__",
  outputDir: "./test-results",

  fullyParallel: false,
  /* Fail the build on CI if you accidentally left test.only in the source code. */
  forbidOnly: !!process.env.CI,
  /* Retry on CI only */
  retries: process.env.CI ? 2 : 0,
  maxFailures: process.env.CI ? 3 : 0,
  /* Opt out of parallel tests on CI. */
  workers: 1,
  reporter: [["html", { outputFolder: "./report" }]],
  use: {
    baseURL,
    viewport: { width: 1280, height: 720 },
    trace: "retain-on-failure",
    video: "on-first-retry",
    screenshot: "only-on-failure",
  },

  webServer: {
    command: !process.env.CI ? `cd ../forms && PORT=${PORT} yarn dev` : "",
    url: baseURL,
    timeout: 120 * 1000,
    reuseExistingServer: true,
  },
  projects: [
    {
      name: "chromium",
      use: {
        ...devices["Desktop Chrome"],
        locale: "en-US",
        timezoneId: "Europe/Paris",
        // Optional: reuse an already installed Chromium instead of Playwright's pinned build.
        launchOptions: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE
          ? { executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE }
          : {},
      },
    },
    {
      name: "webkit",
      use: {
        ...devices["Desktop Safari"],
        locale: "en-US",
        timezoneId: "Europe/Paris",
      },
    },
    {
      name: "firefox",
      use: {
        ...devices["Desktop Firefox"],
        locale: "en-US",
        timezoneId: "Europe/Paris",
      },
    },
  ],
});
