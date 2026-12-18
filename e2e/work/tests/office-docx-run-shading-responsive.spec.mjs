import { expect, test } from "@playwright/test";
import { ARTIFACT_DIR, BASE_URL } from "./support.mjs";
import { OFFICE_READER_HEADERS, officeContent, officeEditor, openOffice, openOfficeDocument, saveOffice } from "./office-support.mjs";
import { expectPdfStructure, installPrintProbe, waitForOfficePrintPdf, openPrintPreview, submitOfficePrint } from "./office-print-support.mjs";

const sourceId = "work-e2e-stored-docx-run-shading";
const sourceVersion = "stored-docx-run-shading-v1";
const colors = ["yellow", "lime", "cyan", "pink", "lavender", "gray", "cyan", "yellow", "gray"];
const rgb = {
  yellow: "rgb(254, 240, 138)", lime: "rgb(217, 249, 157)", cyan: "rgb(186, 230, 253)",
  pink: "rgb(251, 207, 232)", lavender: "rgb(221, 214, 254)", gray: "rgb(229, 231, 235)",
};

async function verifyShading(root) {
  const nodes = root.locator("[data-office-highlight-color]");
  await expect(nodes).toHaveText(["GELBBELEG", "LIMETTENBELEG", "CYANBELEG", "ROSABELEG", "LAVENDELBELEG", "GRAUBELEG", "MISCHBELEG", "KOPFBELEG", "ZELLBELEG"]);
  for (const [index, color] of colors.entries()) {
    await expect(nodes.nth(index)).toHaveAttribute("data-office-highlight-color", color);
    expect(await nodes.nth(index).evaluate((element) => getComputedStyle(element).backgroundColor)).toBe(rgb[color]);
  }
  const normal = root.locator('[data-office-font-size="12"]').filter({ hasText: /^OHNEBELEG$/ });
  await expect(normal).toHaveCount(1);
  expect(await normal.getAttribute("data-office-highlight-color")).toBeNull();
  expect(await normal.evaluate((element) => getComputedStyle(element).backgroundColor)).toBe("rgba(0, 0, 0, 0)");
  const mixed = nodes.nth(6);
  await expect(mixed).toHaveAttribute("data-office-font-family", "mono");
  await expect(mixed).toHaveAttribute("data-office-font-size", "14");
  await expect(mixed).toHaveAttribute("data-office-text-color", "blue");
  await expect(mixed).toHaveAttribute("data-office-vertical-position", "superscript");
  await expect(mixed).toHaveAttribute("data-office-text-case", "uppercase");
  await expect(root.locator("strong")).toContainText("GELBBELEG");
  await expect(root.locator("table th")).toHaveText("KOPFBELEG");
}

test("Office imports bounded direct run shading from a stored DOCX", async ({ page }, testInfo) => {
  test.setTimeout(85_000);
  const denied = await page.request.post(`${BASE_URL}/v1/office/documents/import-previews`, {
    headers: { ...OFFICE_READER_HEADERS, "X-Readable-Object-Ids": sourceId },
    data: { source_object_id: sourceId, source_version_id: sourceVersion },
  });
  expect(denied.status()).toBe(403);
  await openOffice(page);
  if (!(await page.locator("#document-import").isVisible())) await page.locator("#documents-toggle").click();
  await page.locator("#document-import").click();
  const dialog = page.locator("#import-document-dialog");
  const select = dialog.locator("#import-source-select");
  await expect(select).toContainText("Synthetische gespeicherte DOCX-Quelle mit Textschattierungen");
  await select.selectOption(`${sourceId}\u001f${sourceVersion}`);
  const pending = page.waitForResponse((response) => new URL(response.url()).pathname === "/v1/office/documents/import-previews");
  await dialog.getByRole("button", { name: "Sichere Vorschau erstellen" }).click();
  const response = await pending;
  expect(response.status()).toBe(200);
  const preview = await response.json();
  expect(preview.source_object_id).toBe(sourceId);
  expect(preview.source_version_id).toBe(sourceVersion);
  expect(preview.content_persisted).toBe(false);
  await verifyShading(officeEditor(page));
  await page.locator("#document-save").click();
  await expect(page.locator("#save-submit")).toBeDisabled();
  await page.locator("#save-dialog").getByRole("button", { name: "Weiter bearbeiten" }).click();
  const saved = await saveOffice(page);
  expect(saved.document.information_classification).toBe("confidential");
  const exact = await officeContent(page, saved.document.object_id, { versionId: saved.version.version_id });
  expect(exact.content).toEqual(saved.content);
  expect(exact.content.attrs.importProvenance).toEqual(preview.document.attrs.importProvenance);
  await openOfficeDocument(page, saved.document.object_id);
  await verifyShading(officeEditor(page));
  const prints = await installPrintProbe(page, { pdfName: `office-docx-run-shading-${testInfo.project.name}.pdf` });
  await openPrintPreview(page, saved.document.object_id, saved.version.version_id);
  const print = page.locator("#print-preview");
  await verifyShading(print);
  await print.screenshot({ path: `${ARTIFACT_DIR}/office-docx-run-shading-${testInfo.project.name}.png` });
  await submitOfficePrint(page, saved.document.object_id, saved.version.version_id);
  // Chromium produces the PDF artifact asynchronously after the authorized read.
  await waitForOfficePrintPdf(prints);
  expectPdfStructure(prints[0].pdf, ["H1", "P", "Table", "TH", "TD"]);
  expect(prints[0].layout.highlights).toEqual(colors.map((color) => ({ color, rgb: rgb[color] })));

});
