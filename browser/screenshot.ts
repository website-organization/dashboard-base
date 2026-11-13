import type { Page } from "playwright";
import { checkReadableLayout } from "./layout.js";

export async function screenshotImage(page: Page): Promise<Buffer> {
  await checkReadableLayout(page);
  const height = await page.evaluate(() => Math.max(document.documentElement.scrollHeight, document.body.scrollHeight, innerHeight));
  if (height < 600 || height > 12000) throw new Error("SCREENSHOT_LIMIT");
  const content = await page.screenshot({ type: "jpeg", quality: 75, fullPage: true });
  if (content.byteLength > 1_048_576) throw new Error("SCREENSHOT_LIMIT");
  return content;
}
