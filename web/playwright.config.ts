import { defineConfig, devices } from "@playwright/test";

const PORT = Number(process.env.E2E_PORT ?? 4173);

// The tests serve the static export (run `npm run build` first) and mock every API call.
export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["github"], ["list"]] : "list",
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    viewport: { width: 390, height: 844 },
    locale: "it-IT",
    // Deterministic by default: no entrance animation or count-up is ever half-way when a test looks at the page.
    // Specs about motion opt back in with `test.use({ reducedMotion: "no-preference" })`.
    reducedMotion: "reduce",
    timezoneId: "Europe/Rome",
    // The app follows the system theme by default; the suite checks the dark one, theme.spec.ts covers light.
    colorScheme: "dark",
    trace: "retain-on-failure",
  },
  // The map needs WebGL. Recent Chromium falls back to software rendering (SwiftShader) on a machine without a GPU only when told it may;
  // --use-angle=swiftshader would force it on every page and slow the whole suite into flaky layout checks, so only the permission is given.
  projects: [
    {
      name: "chromium",
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 390, height: 844 },
        launchOptions: { args: ["--enable-unsafe-swiftshader"] },
      },
    },
  ],
  webServer: {
    command: "node e2e/static-server.mjs",
    url: `http://127.0.0.1:${PORT}/`,
    reuseExistingServer: !process.env.CI,
    env: { E2E_PORT: String(PORT) },
    timeout: 30_000,
  },
});
