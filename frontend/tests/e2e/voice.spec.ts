import { expect, test } from "@playwright/test";

import { signIn } from "./helpers";

test.describe("Synora Voice", () => {
  test("generates real narration with timed segments and downloads", async ({ page }) => {
    await signIn(page);
    await page.goto("/voice");
    await expect(page.getByLabel(/^Voice \(\d+\)$/)).toBeVisible({ timeout: 30_000 });
    const script = page.getByLabel("Script");
    await script.fill(
      "Synora turns scripts into narration.\n\nEach paragraph gets a natural pause.",
    );
    await expect(page.getByText("words")).toContainText("11 words");
    await page.getByRole("button", { name: "Generate narration" }).click();
    const segments = page.getByRole("list", { name: "Narration segments" });
    await expect(segments).toBeVisible({ timeout: 120_000 });
    await expect(segments.getByRole("listitem")).toHaveCount(2);
    await expect(page.getByRole("link", { name: "WAV" })).toHaveAttribute(
      "href",
      /\/api\/v1\/assets\/.+\/content\?download=true/,
    );
    await expect(page.getByRole("link", { name: "MP3" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Play", exact: true })).toBeVisible();
  });

  test("rejects generation when no script is entered", async ({ page }) => {
    await signIn(page);
    await page.goto("/voice");
    await page.getByLabel("Script").fill("");
    await expect(page.getByRole("button", { name: "Generate narration" })).toBeDisabled();
  });
});
