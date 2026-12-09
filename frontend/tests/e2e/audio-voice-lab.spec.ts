import { expect, test } from "@playwright/test";

import { signIn } from "./helpers";

test.describe("Synora Audio Studio", () => {
  test("applies a preset, renders a preview and measures loudness", async ({ page }) => {
    await signIn(page);
    await page.goto("/audio");
    const source = page.getByLabel("Source audio");
    await expect(source.locator("option", { hasText: "narration-" }).first()).toBeAttached({
      timeout: 30_000,
    });
    const value = await source
      .locator("option", { hasText: "narration-" })
      .first()
      .getAttribute("value");
    await source.selectOption(value ?? "");
    await page.getByLabel("Apply preset").selectOption("podcast");
    await expect(page.locator("ol").getByText("Loudness normalize")).toBeVisible();
    await page.getByRole("button", { name: "Render preview" }).click();
    await expect(page.getByRole("tab", { name: "after" })).toBeEnabled({ timeout: 120_000 });
    await page.getByRole("button", { name: "Measure" }).last().click();
    await expect(page.getByText(/-1[56]\.\d LUFS/)).toBeVisible({ timeout: 60_000 });
  });
});

test.describe("Synora Voice Lab", () => {
  test("requires consent before creating a voice profile", async ({ page }) => {
    await signIn(page);
    await page.goto("/voice-lab");
    await expect(page.getByText("Cloning model unavailable")).toBeVisible({ timeout: 30_000 });
    await page.getByLabel("Profile name").fill("Narrator");
    await page.getByLabel("Speaker's full name").fill("Test Speaker");
    const create = page.getByRole("button", { name: "Create voice profile" });
    await expect(create).toBeDisabled();
    await page.getByRole("checkbox", { name: /I confirm that I am the speaker/ }).check();
    await expect(create).toBeDisabled();
  });

  test("lists built-in voices with filters", async ({ page }) => {
    await signIn(page);
    await page.goto("/voice-lab");
    await page.getByLabel("Filter by language").selectOption("hi");
    await expect(page.getByRole("button", { name: /Preview / }).first()).toBeVisible();
    await expect(page.getByText(/\d+ voices/)).toBeVisible();
  });
});
