import { expect, test } from "@playwright/test";

test("running a scenario from the launcher shows up in experiment results", async ({ page }) => {
  await page.goto("/");

  const experimentsPanel = page.locator("section", {
    has: page.getByRole("heading", { name: "Run Experiments" }),
  });
  await experimentsPanel.locator("select").selectOption("disconnect_before_tool_call");

  await experimentsPanel.getByRole("button", { name: "Run MIRAGE" }).click();
  await expect(page.getByText(/run\(s\) completed/)).toBeVisible({ timeout: 10_000 });

  await page.getByRole("link", { name: "view results" }).click();
  await expect(page).toHaveURL(/\/experiments$/);

  await expect(page.getByText("Scenarios run")).toBeVisible();
  // Scoped to the runs table specifically: re-running this test against a
  // persistent dev server accumulates multiple real rows for the same
  // scenario over time, which is correct behavior, not a bug.
  await expect(page.getByRole("cell", { name: "disconnect_before_tool_call" }).first()).toBeVisible();
  await expect(page.getByText("Baseline comparison — duplicate effect rate")).toBeVisible();
});
