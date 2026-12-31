import { expect, test } from "@playwright/test";
import { ARTIFACT_DIR, BASE_URL } from "./support.mjs";
import { OFFICE_READER_HEADERS, officeContent, officeEditor, openOffice, openOfficeDocument, saveOffice } from "./office-support.mjs";
import { expectPdfStructure, installPrintProbe, waitForOfficePrintPdf, openPrintPreview, submitOfficePrint } from "./office-print-support.mjs";

const sourceId = "work-e2e-stored-docx-line-breaks", sourceVersion = "stored-docx-line-breaks-v1";
const breaks = (node) => (node.type === "hardBreak" ? 1 : 0) + (node.content || []).reduce((sum, child) => sum + breaks(child), 0);

async function verifyBreaks(root) {
  await expect(root.locator("br:not(.ProseMirror-trailingBreak)")).toHaveCount(12);
  await expect(root.locator("h1 br")).toHaveCount(1);
  await expect(root.locator("li br")).toHaveCount(1);
  await expect(root.locator("th br")).toHaveCount(1);
  await expect(root.locator("td br")).toHaveCount(1);
  const paragraph = root.locator("p").filter({ hasText: "ERSTEZEILE" });
  await expect(paragraph).toHaveCount(1);
  expect(await paragraph.innerText()).toBe("ERSTEZEILE\nZWEITEZEILE\nDRITTEZEILE\nVIERTEZEILE");
  await expect(root.locator('strong [data-office-text-color="blue"], [data-office-text-color="blue"] strong')).toHaveCount(2);
}

test("Office imports bounded native hard breaks from a stored DOCX", async ({ page }, testInfo) => {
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
  await expect(dialog.locator("#import-source-select")).toContainText("Synthetische gespeicherte DOCX-Quelle mit Zeilenumbruechen");
  await dialog.locator("#import-source-select").selectOption(`${sourceId}\u001f${sourceVersion}`);
  const pending = page.waitForResponse((response) => new URL(response.url()).pathname === "/v1/office/documents/import-previews");
  await dialog.getByRole("button", { name: "Sichere Vorschau erstellen" }).click();
  const response = await pending;
  expect(response.status()).toBe(200);
  const preview = await response.json();
  expect(preview.source_object_id).toBe(sourceId);
  expect(preview.source_version_id).toBe(sourceVersion);
  expect(preview.content_persisted).toBe(false);
  expect(breaks(preview.document)).toBe(12);
  await verifyBreaks(officeEditor(page));
  await page.locator("#document-save").click();
  await expect(page.locator("#save-submit")).toBeDisabled();
  await page.locator("#save-dialog").getByRole("button", { name: "Weiter bearbeiten" }).click();
  const saved = await saveOffice(page);
  expect(saved.document.information_classification).toBe("confidential");
  const exact = await officeContent(page, saved.document.object_id, { versionId: saved.version.version_id });
  expect(exact.content).toEqual(saved.content);
  expect(exact.content.attrs.importProvenance).toEqual(preview.document.attrs.importProvenance);
  expect(breaks(exact.content)).toBe(12);
  await openOfficeDocument(page, saved.document.object_id);
  await verifyBreaks(officeEditor(page));
  const prints = await installPrintProbe(page, { pdfName: `office-docx-line-breaks-${testInfo.project.name}.pdf` });
  await openPrintPreview(page, saved.document.object_id, saved.version.version_id);
  const print = page.locator("#print-preview");
  await verifyBreaks(print);
  await print.screenshot({ path: `${ARTIFACT_DIR}/office-docx-line-breaks-${testInfo.project.name}.png` });
  await submitOfficePrint(page, saved.document.object_id, saved.version.version_id);
  await waitForOfficePrintPdf(prints);
  expectPdfStructure(prints[0].pdf, ["H1", "P", "Table", "TH", "TD"]);
  expect((prints[0].snapshot.html.match(/<br\s*\/?\s*>/g) || []).length).toBe(12);
});
