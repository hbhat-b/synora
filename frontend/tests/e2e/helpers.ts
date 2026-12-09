import { expect, type Page } from "@playwright/test";

export const E2E_EMAIL = process.env.SYNORA_E2E_EMAIL ?? "";
export const E2E_PASSWORD = process.env.SYNORA_E2E_PASSWORD ?? "";

export async function signIn(page: Page): Promise<void> {
  if (!E2E_EMAIL || !E2E_PASSWORD) {
    throw new Error("Set SYNORA_E2E_EMAIL and SYNORA_E2E_PASSWORD for end-to-end tests");
  }
  await page.goto("/auth/sign-in");
  await page.getByLabel("Email").fill(E2E_EMAIL);
  await page.getByLabel("Password").fill(E2E_PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/dashboard/, { timeout: 60_000 });
}
