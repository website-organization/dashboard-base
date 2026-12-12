import type { Page } from "playwright";

export async function recordInspectionLayout(page: Page, errors: string[]): Promise<void> {
  try {
    await checkReadableLayout(page);
  } catch {
    if (!errors.includes("INSPECTION_LAYOUT_FAILED")) errors.push("INSPECTION_LAYOUT_FAILED");
  }
}

export async function checkReadableLayout(page: Page): Promise<void> {
  const viewport = page.viewportSize();
  const fits = viewport && (await page.evaluate((width) => document.documentElement.scrollWidth <= width, viewport.width));
  if (!fits) throw new Error("LAYOUT_OVERFLOW");
  const clipped = await page.evaluate(() => {
    for (const element of document.querySelectorAll<HTMLElement>("h1, h2, h3, button")) {
      const style = getComputedStyle(element);
      const bounds = element.getBoundingClientRect();
      if (bounds.width < 8 || bounds.height < 8 || style.visibility !== "visible" || element.closest('[aria-hidden="true"]')) continue;
      if (style.clipPath !== "none" || style.clip !== "auto") continue;
      const range = document.createRange();
      range.selectNodeContents(element);
      const text = [...range.getClientRects()].filter((rect) => rect.width > 0 && rect.height > 0);
      for (let parent: HTMLElement | null = element; parent; parent = parent.parentElement) {
        const boundary = parent.getBoundingClientRect();
        const overflow = getComputedStyle(parent);
        const horizontal = ["hidden", "clip"].includes(overflow.overflowX);
        const vertical = ["hidden", "clip"].includes(overflow.overflowY);
        if (
          text.some(
            (rect) =>
              (horizontal && (rect.left < boundary.left - 2 || rect.right > boundary.right + 2)) ||
              (vertical && (rect.top < boundary.top - 2 || rect.bottom > boundary.bottom + 2)),
          )
        )
          return true;
      }
    }
    return false;
  });
  if (clipped) throw new Error("TEXT_CLIPPED");
}
