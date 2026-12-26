import { expect, test, type Page } from "@playwright/test";

async function runTaskFromLauncher(page: Page): Promise<void> {
  const launcherPanel = page.locator("section", {
    has: page.getByRole("heading", { name: "Experiment Launcher" }),
  });
  await launcherPanel.getByRole("button", { name: "Run MIRAGE" }).click();
}

function taskTab(page: Page, name: string) {
  // Scoped to the task page's own tab strip: React Flow timeline nodes
  // also carry role="button", and their labels are ledger event names
  // (e.g. "capsule.created") that substring-match tab labels like
  // "Capsule" - exact, scoped matching avoids both that and the nested
  // Capsule Inspector tab strip's own "Effects" sub-tab.
  return page.getByTestId("task-tabs").getByRole("button", { name, exact: true });
}

function capsuleTab(page: Page, name: string) {
  return page.getByTestId("capsule-tabs").getByRole("button", { name, exact: true });
}

/**
 * Drives the primary demonstration scenario (spec section 5) entirely
 * through the browser: launch a task configured with COMMIT_THEN_TIMEOUT,
 * start it, disconnect (hand off to local), reconnect (reconcile), and
 * verify every screen the operator would actually look at along the way —
 * timeline, capsule, effect fingerprint/duplicate-matches, and
 * reconciliation outcome. The backend's cloud model is a scripted
 * MockModelAdapter (MIRAGE_E2E_MOCK_MODELS=true — see
 * apps/web/playwright.config.ts), everything else is the real mechanism.
 */
test("commit-then-timeout task completes end to end through the UI", async ({ page }) => {
  await page.goto("/");

  // The launcher's default message + default COMMIT_THEN_TIMEOUT tool
  // failure mode already match the primary demo scenario.
  await runTaskFromLauncher(page);

  await page.waitForURL(/\/tasks\/.+/);
  await expect(page.getByTestId("task-status")).toHaveText("RUNNING_CLOUD");

  await page.getByRole("button", { name: "Start" }).click();
  await expect(page.getByTestId("task-status")).toHaveText("CHECKPOINTING");

  // Effects tab: one effect, initially uncertain (COMMIT_UNKNOWN).
  await taskTab(page, "Effects").click();
  await expect(page.getByText(/SEND_EMAIL — send_summary_to_ahmed/)).toBeVisible();
  await expect(page.getByTestId("effect-status")).toHaveText("COMMIT_UNKNOWN");
  await expect(page.getByText("Semantic fingerprint")).toBeVisible();
  await expect(
    page.getByText("None — this fingerprint resolves to exactly one canonical effect"),
  ).toBeVisible();

  // Disconnect: hands off to a local branch, produces a capsule.
  await page.getByRole("button", { name: "Disconnect (hand off to local)" }).click();
  await expect(page.getByTestId("task-status")).toHaveText("RUNNING_LOCAL");

  await taskTab(page, "Timeline").click();
  await expect(page.getByText(/handoff\.completed/)).toBeVisible();

  await taskTab(page, "Capsule").click();
  await expect(capsuleTab(page, "Objective")).toBeVisible();
  // The task objective also appears in the Task header panel above - this
  // checks the Capsule Inspector's own Objective tab rendered its content.
  await expect(page.getByText("No constraints recorded.")).toBeVisible();
  await capsuleTab(page, "Raw JSON").click();
  await expect(page.getByText(/"capsule_hash"/)).toBeVisible();

  // Reconnect: reconciliation verifies the COMMIT_UNKNOWN effect and
  // canonicalizes - the primary claim (spec section 5) is exactly this:
  // one committed effect, zero duplicates.
  await page.getByRole("button", { name: "Reconnect (reconcile)" }).click();
  await expect(page.getByTestId("task-status")).toHaveText("COMPLETED", { timeout: 10_000 });

  await taskTab(page, "Effects").click();
  await expect(page.getByTestId("effect-status")).toHaveText("COMMITTED");

  await taskTab(page, "Reconciliation").click();
  await expect(page.getByTestId("reconciliation-status")).toHaveText("COMPLETED");
  await expect(page.getByText("Conflicts detected (0)")).toBeVisible();

  await taskTab(page, "Timeline").click();
  await expect(page.getByText(/reconciliation\.completed/)).toBeVisible();
});

test("a task not yet disconnected shows no capsule", async ({ page }) => {
  await page.goto("/");
  await runTaskFromLauncher(page);
  await page.waitForURL(/\/tasks\/.+/);

  await taskTab(page, "Capsule").click();
  await expect(page.getByText(/has not handed off to local/)).toBeVisible();
});
