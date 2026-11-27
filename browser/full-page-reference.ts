import type { Page } from "playwright";

export async function fullPageReference(page: Page): Promise<{ content: Buffer; height: number }> {
  const height = await page.evaluate(async () => {
    await document.fonts.ready;
    for (let top = 0; top < Math.min(document.documentElement.scrollHeight, 24000); top += innerHeight) {
      scrollTo(0, top);
      await new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve())));
    }
    scrollTo(0, 0);
    return Math.max(innerHeight, document.documentElement.scrollHeight);
  });
  if (height > 24000) throw new Error("FUNCTION_REFERENCE_SCROLL_LIMIT");
  for (const quality of [75, 60, 45, 30]) {
    const content = await page.screenshot({ type: "jpeg", quality, animations: "disabled", fullPage: true });
    const after = await page.evaluate(() => Math.max(innerHeight, document.documentElement.scrollHeight));
    if (after !== height) throw new Error("FUNCTION_REFERENCE_HEIGHT_CHANGED");
    if (content.byteLength <= 1_048_576) return { content, height };
  }
  throw new Error("FUNCTION_REFERENCE_IMAGE_LIMIT");
}
