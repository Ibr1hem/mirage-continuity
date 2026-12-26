// One-off screenshot capture for the patent evidence package (Phase 15).
// Run with both servers already up (see package.json's `capture-screenshots`
// script, which starts them itself). Not part of the Playwright test suite -
// this produces evidence artifacts, it does not assert anything.
import { chromium } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const outDir = path.resolve(__dirname, "..", "..", "..", "docs", "screenshots");
mkdirSync(outDir, { recursive: true });

const baseUrl = process.env.MIRAGE_WEB_URL ?? "http://localhost:3000";

async function main() {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });

  await page.goto(baseUrl);
  await page.waitForSelector("text=Experiment Launcher");
  await page.screenshot({ path: path.join(outDir, "01-launcher.png") });

  const launcherPanel = page.locator("section", {
    has: page.getByRole("heading", { name: "Experiment Launcher" }),
  });
  await launcherPanel.getByRole("button", { name: "Run MIRAGE" }).click();
  await page.waitForURL(/\/tasks\/.+/);
  await page.getByRole("button", { name: "Start" }).click();
  await page.waitForSelector("text=CHECKPOINTING");
  await page.screenshot({ path: path.join(outDir, "02-task-checkpointing.png") });

  await page.getByTestId("task-tabs").getByRole("button", { name: "Effects", exact: true }).click();
  await page.waitForSelector("text=Semantic fingerprint");
  await page.screenshot({ path: path.join(outDir, "03-effect-inspector-commit-unknown.png") });

  await page.getByRole("button", { name: "Disconnect (hand off to local)" }).click();
  await page.waitForSelector("text=RUNNING_LOCAL");
  await page.getByTestId("task-tabs").getByRole("button", { name: "Capsule", exact: true }).click();
  await page.waitForSelector("text=Objective");
  await page.screenshot({ path: path.join(outDir, "04-capsule-inspector.png") });

  await page
    .getByTestId("capsule-tabs")
    .getByRole("button", { name: "Raw JSON", exact: true })
    .click();
  await page.waitForSelector("text=capsule_hash");
  await page.screenshot({ path: path.join(outDir, "05-capsule-raw-json.png") });

  await page.getByTestId("task-tabs").getByRole("button", { name: "Timeline", exact: true }).click();
  await page.waitForSelector("text=handoff.completed");
  await page.screenshot({ path: path.join(outDir, "06-execution-timeline.png") });

  await page.getByRole("button", { name: "Reconnect (reconcile)" }).click();
  await page.waitForSelector("text=COMPLETED");
  await page.getByTestId("task-tabs").getByRole("button", { name: "Reconciliation", exact: true }).click();
  await page.waitForSelector("text=Conflicts detected");
  await page.screenshot({ path: path.join(outDir, "07-reconciliation-completed.png") });

  await page.getByTestId("task-tabs").getByRole("button", { name: "Effects", exact: true }).click();
  await page.waitForSelector("text=COMMITTED");
  await page.screenshot({ path: path.join(outDir, "08-effect-committed.png") });

  await page.goto(`${baseUrl}/experiments`);
  await page.waitForSelector("text=Suite Summary");
  await page.screenshot({ path: path.join(outDir, "09-experiments.png") });

  await page.goto(`${baseUrl}/system`);
  await page.waitForSelector("text=Model Health");
  await page.screenshot({ path: path.join(outDir, "10-system-status.png") });

  await browser.close();
  console.log(`Screenshots written to ${outDir}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
