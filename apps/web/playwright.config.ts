import { existsSync } from "node:fs";
import path from "node:path";
import { defineConfig } from "@playwright/test";

const repoRoot = path.resolve(__dirname, "..", "..");
// Use the repo's virtual environment when there is one (Windows or
// macOS/Linux layout), otherwise whatever `python` is on PATH (CI).
const pythonBin =
  [
    path.join(repoRoot, ".venv", "Scripts", "python.exe"),
    path.join(repoRoot, ".venv", "bin", "python"),
  ].find((candidate) => existsSync(candidate)) ?? "python";
const apiSrcDir = path.join(repoRoot, "apps", "api", "src");
const e2eDbPath = path.join(__dirname, ".e2e-mirage.db").replace(/\\/g, "/");

export default defineConfig({
  testDir: "./tests",
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: [["list"]],
  use: {
    baseURL: "http://localhost:3000",
    trace: "on-first-retry",
    // Set PLAYWRIGHT_CHANNEL=chrome to use an installed Chrome.
    channel: process.env.PLAYWRIGHT_CHANNEL || undefined,
  },
  webServer: [
    {
      // Real FastAPI backend (Phase 12), with MIRAGE_E2E_MOCK_MODELS
      // swapping in a scripted MockModelAdapter for the cloud model - see
      // `apps/api/src/mirage_api/dependencies.py` - since this sandboxed
      // environment has no real Anthropic credentials. Everything else
      // (routing, persistence, the continuity mechanism itself) is real.
      command: `"${pythonBin}" -m uvicorn mirage_api.main:app --app-dir "${apiSrcDir}" --port 8000`,
      url: "http://localhost:8000/api/v1/health",
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
      env: {
        MIRAGE_ENV: "development",
        MIRAGE_DEV_ROUTES: "true",
        MIRAGE_E2E_MOCK_MODELS: "true",
        MIRAGE_DATABASE_URL: `sqlite:///${e2eDbPath}`,
      },
    },
    {
      // CI tests the production build (run `pnpm build` first), which avoids
      // clicking before a cold dev server has finished compiling a page.
      command: process.env.CI ? "pnpm start" : "pnpm dev",
      url: "http://localhost:3000",
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
    },
  ],
});
