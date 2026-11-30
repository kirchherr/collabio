import { expect, test } from "@playwright/test";
import { ARTIFACT_DIR, BASE_URL } from "./support.mjs";
import { OFFICE_READER_HEADERS, officeContent, officeEditor, openOffice, openOfficeDocument, saveOffice } from "./office-support.mjs";
import { expectPdfStructure, installPrintProbe, waitForOfficePrintPdf, openPrintPreview, submitOfficePrint } from "./office-print-support.mjs";

const sourceId = "work-e2e-stored-docx-letter-spacing";
const sourceVersion = "stored-docx-letter-spacing-v2";
const positions = ["normal", "tight", "normal", "wide", "tight", "normal", "wide", "wide", "wide", "tight"];
const sizes = [16, 10, 10, 10, 20, 20, 20, 10, 20, 10];
const rows = [["ENG10", 10, "tight"], ["NORMAL10", 10, "normal"], ["WEIT10", 10, "wide"],
  ["ENG20", 20, "tight"], ["NORMAL20", 20, "normal"], ["WEIT20", 20, "wide"]];
const pixels = (size, value) => value === "normal" ? 0 : size * 96 / 72 * (value === "tight" ? -0.02 : 0.08);

async function verifySpacing(root) {
  const nodes = root.locator("[data-office-letter-spacing]");
  await expect(nodes).toHaveCount(10);
  await expect(nodes).toHaveText(["ZEICHENABSTAENDE", "MMMMMMMMMM", "MMMMMMMMMM", "MMMMMMMMMM", "MMMMMMMMMM", "MMMMMMMMMM", "MMMMMMMMMM", "MISCHBELEG", "KOPFBELEG", "ZELLBELEG"]);
  for (const [index, value] of positions.entries()) {
    await expect(nodes.nth(index)).toHaveAttribute("data-office-letter-spacing", value);
    const css = await nodes.nth(index).evaluate((element) => getComputedStyle(element).letterSpacing);
    if (value === "normal") expect(css).toBe("normal");
    else expect(parseFloat(css)).toBeCloseTo(pixels(sizes[index], value), 3);
  }
  for (const [label, size, value] of rows) {
    const paragraph = root.locator("p").filter({ hasText: new RegExp("^" + label + " MMMMMMMMMM$") });
    const word = paragraph.locator('[data-office-font-family="mono"]');
    await expect(word).toHaveCount(1);
    await expect(word).toHaveAttribute("data-office-font-size", String(size));
    expect(await word.getAttribute("data-office-letter-spacing")).toBe(value);
    if (value === "normal") expect(await word.evaluate((element) => getComputedStyle(element).letterSpacing)).toBe("normal");
  }
  const mixed = nodes.nth(7);
  await expect(mixed).toHaveAttribute("data-office-text-color", "blue");
  await expect(mixed).toHaveAttribute("data-office-highlight-color", "cyan");
  await expect(mixed).toHaveAttribute("data-office-vertical-position", "superscript");
  await expect(mixed).toHaveAttribute("data-office-text-case", "uppercase");
  await expect(root.locator("table th")).toHaveText("KOPFBELEG");
}

test("Office imports bounded direct letter spacing from a stored DOCX", async ({ page }, testInfo) => {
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
  await expect(select).toContainText("Synthetische gespeicherte DOCX-Quelle mit Zeichenabstaenden");
  await select.selectOption(`${sourceId}\u001f${sourceVersion}`);
  const pending = page.waitForResponse((response) => new URL(response.url()).pathname === "/v1/office/documents/import-previews");
  await dialog.getByRole("button", { name: "Sichere Vorschau erstellen" }).click();
  const response = await pending;
  expect(response.status()).toBe(200);
  const preview = await response.json();
  expect(preview.source_object_id).toBe(sourceId);
  expect(preview.source_version_id).toBe(sourceVersion);
  expect(preview.content_persisted).toBe(false);
  await verifySpacing(officeEditor(page));
  await page.locator("#document-save").click();
  await expect(page.locator("#save-submit")).toBeDisabled();
  await page.locator("#save-dialog").getByRole("button", { name: "Weiter bearbeiten" }).click();
  const saved = await saveOffice(page);
  expect(saved.document.information_classification).toBe("confidential");
  const exact = await officeContent(page, saved.document.object_id, { versionId: saved.version.version_id });
  expect(exact.content).toEqual(saved.content);
  expect(exact.content.attrs.importProvenance).toEqual(preview.document.attrs.importProvenance);
  await openOfficeDocument(page, saved.document.object_id);
  await verifySpacing(officeEditor(page));
  const prints = await installPrintProbe(page, { pdfName: `office-docx-letter-spacing-${testInfo.project.name}.pdf` });
  await openPrintPreview(page, saved.document.object_id, saved.version.version_id);
  const print = page.locator("#print-preview");
  await verifySpacing(print);
  await print.screenshot({ path: `${ARTIFACT_DIR}/office-docx-letter-spacing-${testInfo.project.name}.png` });
  await submitOfficePrint(page, saved.document.object_id, saved.version.version_id);
  // Chromium produces the PDF artifact asynchronously after the authorized read.
  await waitForOfficePrintPdf(prints);
  expectPdfStructure(prints[0].pdf, ["H1", "P", "Table", "TH", "TD"]);
  expect(prints[0].layout.letterSpacings).toHaveLength(10);
  for (const [index, value] of positions.entries()) {
    expect(prints[0].layout.letterSpacings[index].value).toBe(value);
    expect(prints[0].layout.letterSpacings[index].pixels).toBeCloseTo(pixels(sizes[index], value), 3);
  }

});
