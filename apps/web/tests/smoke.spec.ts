import { expect, test } from "@playwright/test";

test("operator console loads and nav works", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Experiment Launcher — Run a Task" })).toBeVisible();

  await page.getByRole("link", { name: "Experiments" }).click();
  await expect(page).toHaveURL(/\/experiments$/);
  await expect(page.getByRole("heading", { name: "Suite Summary" })).toBeVisible();

  await page.getByRole("link", { name: "System" }).click();
  await expect(page).toHaveURL(/\/system$/);
  await expect(page.getByRole("heading", { name: "Model Health" })).toBeVisible();
});
