import type { Page } from "playwright";

function jpegDimensions(content: Buffer): { height: number; width: number } {
  if (content.readUInt16BE(0) !== 0xffd8) throw new Error("FUNCTION_REFERENCE_IMAGE_FORMAT");
  for (let offset = 2; offset + 8 < content.length; ) {
    if (content[offset] !== 0xff) throw new Error("FUNCTION_REFERENCE_IMAGE_FORMAT");
    const marker = content[offset + 1];
    if (marker === undefined) break;
    if (marker === 0xff) {
      offset++;
      continue;
    }
    const length = content.readUInt16BE(offset + 2);
    if (length < 2 || offset + 2 + length > content.length) break;
    if (marker >= 0xc0 && marker <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(marker))
      return { height: content.readUInt16BE(offset + 5), width: content.readUInt16BE(offset + 7) };
    offset += 2 + length;
  }
  throw new Error("FUNCTION_REFERENCE_IMAGE_FORMAT");
}

export async function fullPageReference(page: Page, maximumBytes = 1_048_576): Promise<{ content: Buffer; height: number; width: number }> {
  if (![1_048_576, 4_194_304].includes(maximumBytes)) throw new Error("FUNCTION_REFERENCE_IMAGE_BOUND");
  const viewport = await page.evaluate(async () => {
    await document.fonts.ready;
    for (let top = 0; top < Math.min(document.documentElement.scrollHeight, 24000); top += innerHeight) {
      scrollTo(0, top);
      await new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve())));
    }
    scrollTo(0, 0);
    if (Math.max(innerWidth, document.documentElement.scrollWidth) > 24000) throw new Error("FUNCTION_REFERENCE_WIDTH_LIMIT");
    if (Math.max(innerHeight, document.documentElement.scrollHeight) > 24000) throw new Error("FUNCTION_REFERENCE_SCROLL_LIMIT");
    return { width: innerWidth, height: innerHeight };
  });
  for (const quality of [75, 60, 45, 30]) {
    const content = await page.screenshot({ type: "jpeg", quality, animations: "disabled", fullPage: true });
    const dimensions = jpegDimensions(content);
    if (dimensions.width > 24000) throw new Error("FUNCTION_REFERENCE_WIDTH_LIMIT");
    if (dimensions.height > 24000) throw new Error("FUNCTION_REFERENCE_SCROLL_LIMIT");
    if (dimensions.width < viewport.width || dimensions.height < viewport.height) throw new Error("FUNCTION_REFERENCE_IMAGE_AREA");
    if (content.byteLength <= maximumBytes) return { content, ...dimensions };
  }
  throw new Error("FUNCTION_REFERENCE_IMAGE_LIMIT");
}
