import { expect, test } from "@playwright/test";
import { BASE_URL } from "./support.mjs";
import { showDocumentList } from "./office-support.mjs";

test("Office exposes local editor notices without leaving the document", async ({ page }) => {
  await page.goto(`${BASE_URL}/office`);
  await showDocumentList(page);
  const link = page.getByRole("link", { name: "Lizenzen des Editors" });
  await expect(link).toBeVisible();
  await expect(link).toHaveAttribute("href", "/office/licenses");
  const [notice] = await Promise.all([page.waitForEvent("popup"), link.click()]);
  await expect(notice).toHaveURL(`${BASE_URL}/office/licenses`);
  await expect(notice.locator("body")).toContainText("@tiptap/core@");
  await expect(notice.locator("body")).toContainText("Permission is hereby granted");
  expect(await notice.evaluate(() => window.opener === null)).toBe(true);
  await expect(page).toHaveURL(`${BASE_URL}/office`);
});
