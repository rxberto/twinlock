import { defineConfig, devices } from "@playwright/test";

// Two servers, both on 127.0.0.1 only:
// - the public demo (static build, example bank), as GitHub Pages serves it;
// - `twinlock ui` on a throwaway twin: the example bank plus a server whose name is HTML.
const DEMO = "http://127.0.0.1:8767";
const LOCAL = "http://127.0.0.1:8766";
const desktop = { viewport: { width: 1280, height: 800 }, locale: "es-ES" };
const phone = { ...devices["Pixel 7"], viewport: { width: 390, height: 844 }, locale: "es-ES" };
const screenshots = process.env.TWINLOCK_SCREENSHOTS === "1";

export default defineConfig({
  testDir: "e2e",
  outputDir: "test-results",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: 0,
  reporter: process.env.CI ? [["list"], ["github"]] : [["line"]],
  use: { trace: "off", screenshot: "off", video: "off" },
  projects: screenshots
    ? [{ name: "screenshots", testMatch: "screenshots.ts", use: { baseURL: DEMO, ...desktop } }]
    : [
        { name: "demo-desktop", testMatch: "demo.spec.ts", use: { baseURL: DEMO, ...desktop } },
        { name: "demo-phone", testMatch: "demo.spec.ts", use: { baseURL: DEMO, ...phone } },
        { name: "local", testMatch: "local.spec.ts", use: { baseURL: LOCAL, ...desktop } },
      ],
  webServer: [
    {
      command: "npx vite preview --mode demo --host 127.0.0.1 --port 8767 --strictPort",
      url: `${DEMO}/`,
      reuseExistingServer: !process.env.CI,
      timeout: 30_000,
    },
    ...(screenshots
      ? []
      : [
          {
            command: "uv run --locked --quiet python ../scripts/e2e_server.py 8766",
            url: `${LOCAL}/api/v1/summary`,
            reuseExistingServer: !process.env.CI,
            timeout: 120_000,
          },
        ]),
  ],
});
