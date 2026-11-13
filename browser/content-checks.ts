import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import type { Page } from "playwright";

export interface ContentChecks {
  texts: string[];
  images: { alt: string; sha256: string }[];
}

export function contentChecks(value: unknown): ContentChecks {
  if (typeof value !== "object" || value === null || Array.isArray(value)) throw new Error("CONTENT_CHECKS_INVALID");
  const record = value as Record<string, unknown>;
  if (Object.keys(record).sort().join() !== "images,texts") throw new Error("CONTENT_CHECKS_FIELDS");
  if (!Array.isArray(record.texts) || record.texts.length > 7 || !Array.isArray(record.images) || record.images.length > 3)
    throw new Error("CONTENT_CHECKS_LIMIT");
  if (record.texts.some((text: unknown) => typeof text !== "string" || !text.trim() || text.length > 600)) throw new Error("CONTENT_CHECKS_TEXT");
  for (const image of record.images as unknown[]) {
    if (typeof image !== "object" || image === null || Array.isArray(image)) throw new Error("CONTENT_CHECKS_IMAGE");
    const item = image as Record<string, unknown>;
    if (
      Object.keys(item).sort().join() !== "alt,sha256" ||
      typeof item.alt !== "string" ||
      !item.alt.trim() ||
      item.alt.length > 300 ||
      typeof item.sha256 !== "string" ||
      !/^[a-f0-9]{64}$/.test(item.sha256)
    )
      throw new Error("CONTENT_CHECKS_IMAGE");
  }
  return record as unknown as ContentChecks;
}

export async function inspectRequestedContent(page: Page, checks?: ContentChecks): Promise<void> {
  if (!checks) return;
  for (const text of checks.texts) {
    const visible = await page.getByText(text, { exact: true }).first().isVisible();
    assert.ok(visible, "INTERACTIVE_REQUESTED_TEXT_MISSING");
  }
  for (const expected of checks.images) {
    const image = page.getByAltText(expected.alt, { exact: true });
    assert.ok(await image.isVisible(), "INTERACTIVE_REQUESTED_IMAGE_MISSING");
    assert.ok(await image.evaluate((node) => node instanceof HTMLImageElement && node.complete && node.naturalWidth > 0), "INTERACTIVE_IMAGE_BROKEN");
    const address = new URL((await image.getAttribute("src")) ?? "", page.url());
    assert.equal(address.origin, new URL(page.url()).origin, "INTERACTIVE_REQUESTED_IMAGE_ORIGIN");
    const response = await page.request.get(address.href);
    assert.equal(response.status(), 200, "INTERACTIVE_REQUESTED_IMAGE_UNAVAILABLE");
    assert.equal(
      createHash("sha256")
        .update(await response.body())
        .digest("hex"),
      expected.sha256,
      "INTERACTIVE_REQUESTED_IMAGE_CHANGED",
    );
  }
}
