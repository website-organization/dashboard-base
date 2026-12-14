import type { Page } from "playwright";
import { fullPageReference, jpegDimensions } from "./full-page-reference.js";

export async function originalReference(page: Page, errors: string[], allowPartial: boolean) {
  try {
    return await fullPageReference(page, 4_194_304);
  } catch (error) {
    if (!allowPartial || page.isClosed()) throw error;
    const content = await page.screenshot({ type: "jpeg", quality: 75, animations: "disabled", fullPage: false });
    const dimensions = jpegDimensions(content);
    const reason = error instanceof Error ? error.message : String(error);
    errors.push(`ORIGINAL_FULL_PAGE_SCREENSHOT_UNAVAILABLE: Nur sichtbarer Seitenausschnitt aufgenommen. ${reason.slice(0, 250)}`);
    return { content, ...dimensions };
  }
}
