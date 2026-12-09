import { expect, test } from "@playwright/test";

import { signIn } from "./helpers";

test.describe("Synora Captions", () => {
  test("generates captions from narration, edits a cue and exports SRT", async ({ page }) => {
    await signIn(page);
    await page.goto("/captions");
    const source = page.getByLabel("Generate captions from");
    const option = source.locator("optgroup[label^='Narration'] option").first();
    await expect(option).toBeAttached({ timeout: 30_000 });
    await source.selectOption((await option.getAttribute("value")) ?? "");

    const captions = page.getByRole("list", { name: "Captions" });
    await expect(captions).toBeVisible({ timeout: 30_000 });
    const firstText = page.getByLabel("Cue 1 text");
    await expect(firstText).not.toHaveValue("");
    await firstText.fill("Edited caption text.");
    await page.getByRole("button", { name: "Save cues" }).click();
    await expect(page.getByRole("button", { name: "Save cues" })).toBeDisabled();

    const href = await page.getByRole("link", { name: "SRT" }).getAttribute("href");
    const response = await page.request.get(href ?? "");
    expect(response.status()).toBe(200);
    expect(await response.text()).toContain("Edited caption text.");
  });
});
