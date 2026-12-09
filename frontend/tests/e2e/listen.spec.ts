import { expect, test } from "@playwright/test";

import { signIn } from "./helpers";

test.describe("Synora Listen", () => {
  test("transcribes media, seeks by word, edits text and exports subtitles", async ({ page }) => {
    await signIn(page);
    await page.goto("/listen");
    const media = page.getByLabel("Media");
    await expect(media.locator("option", { hasText: "narration-" }).first()).toBeAttached({
      timeout: 30_000,
    });
    const value = await media
      .locator("option", { hasText: "narration-" })
      .first()
      .getAttribute("value");
    await media.selectOption(value ?? "");
    await page.getByLabel("Language").selectOption("en");
    await page.getByRole("button", { name: "Transcribe" }).click();

    const transcript = page.getByRole("list", { name: "Transcript" });
    await expect(transcript).toBeVisible({ timeout: 180_000 });
    await expect(page.getByText("word timestamps")).toBeVisible();
    const firstWord = transcript.getByRole("button", { name: /^[A-Za-z]/ }).first();
    await expect(firstWord).toHaveAttribute("title", /0:00/);
    await firstWord.click();

    const editButton = transcript.getByRole("button", { name: /Edit segment at/ }).first();
    await editButton.focus();
    await editButton.click();
    await page.getByLabel("Segment text").fill("Edited in the browser.");
    await page.getByRole("button", { name: "Save segment" }).click();
    await expect(transcript.getByText("Edited in the browser.")).toBeVisible();
    await expect(page.getByLabel("Transcript version")).toContainText("Version 2 (current)");

    await expect(page.getByRole("link", { name: "SRT" })).toHaveAttribute(
      "href",
      /export\?format=srt/,
    );
    const response = await page.request.get(
      (await page.getByRole("link", { name: "VTT" }).getAttribute("href")) ?? "",
    );
    expect(response.status()).toBe(200);
    expect(await response.text()).toContain("WEBVTT");
  });
});
