import { execFileSync } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { expect, test } from "@playwright/test";

import { signIn } from "./helpers";

function makeVideo(): string {
  const path = join(mkdtempSync(join(tmpdir(), "synora-e2e-")), "studio-demo.mp4");
  execFileSync("ffmpeg", [
    "-loglevel",
    "error",
    "-y",
    "-f",
    "lavfi",
    "-i",
    "testsrc2=size=640x360:rate=25:duration=3",
    "-f",
    "lavfi",
    "-i",
    "sine=frequency=330:duration=3",
    "-c:v",
    "libx264",
    "-pix_fmt",
    "yuv420p",
    "-shortest",
    path,
  ]);
  return path;
}

test.describe("Synora Video Studio", () => {
  test("builds a timeline, replaces narration and exports an MP4", async ({ page }) => {
    test.setTimeout(240_000);
    await signIn(page);
    await page.goto("/projects");
    const name = `Studio ${Date.now()}`;
    await page.getByLabel("New project name").fill(name);
    await page.getByRole("button", { name: "Create" }).click();
    await expect(page.getByText(name)).toBeVisible();

    await page.goto("/studio");
    await page.getByLabel("Project").selectOption({ label: name });
    await page.locator('input[type="file"]').setInputFiles(makeVideo());
    await expect(
      page.getByLabel("Source video").locator("option", { hasText: "studio-demo.mp4" }),
    ).toBeAttached({ timeout: 60_000 });
    await expect(page.getByLabel("Source video")).not.toHaveValue("");
    await page.getByRole("button", { name: "Create timeline" }).click();

    const timeline = page.getByRole("region", { name: "Timeline" });
    await expect(timeline).toBeVisible({ timeout: 30_000 });
    await expect(
      timeline.getByRole("button", { name: /Source video: Clip at 0:00/ }),
    ).toBeVisible();

    await page.getByRole("button", { name: "Mute Original audio" }).click();
    await page
      .getByRole("button", { name: /as narration$/ })
      .first()
      .click();
    await expect(
      timeline.getByRole("button", { name: /Replacement narration: Clip/ }),
    ).toBeVisible();
    await expect(page.getByText(/Saved · version/)).toBeVisible({ timeout: 15_000 });

    await page.getByLabel("Export preset").selectOption("720p");
    await page.getByRole("button", { name: "Export MP4" }).click();
    await expect(page.getByText("Export ready · 1280×720")).toBeVisible({ timeout: 180_000 });
    const href = await page.getByRole("link", { name: /Download MP4/ }).getAttribute("href");
    const response = await page.request.get(href ?? "");
    expect(response.status()).toBe(200);
    expect(response.headers()["content-type"]).toBe("video/mp4");
  });
});
