import type { Page } from "playwright";
import { isGoogleMapEmbed } from "./google-map-requests.js";

export async function waitVisibleEmbeddedFrames(page: Page): Promise<void> {
  const viewport = page.viewportSize();
  if (!viewport) return;
  for (const frame of page.frames()) {
    if (frame === page.mainFrame()) continue;
    const element = await frame.frameElement();
    const bounds = await element.boundingBox();
    if (!bounds || !(await element.isVisible())) continue;
    if (bounds.x >= viewport.width || bounds.y >= viewport.height || bounds.x + bounds.width <= 0 || bounds.y + bounds.height <= 0) continue;
    const visible = await element.evaluate((element) => {
      if (!(element instanceof Element)) return false;
      const bounds = element.getBoundingClientRect();
      let left = Math.max(0, bounds.left),
        right = Math.min(innerWidth, bounds.right);
      let top = Math.max(0, bounds.top),
        bottom = Math.min(innerHeight, bounds.bottom);
      for (let node: Element | null = element; node; node = node.parentElement) {
        const style = getComputedStyle(node);
        if (style.display === "none" || style.visibility !== "visible" || Number(style.opacity) === 0 || node.getAttribute("aria-hidden") === "true")
          return false;
        const rectangle = node.getBoundingClientRect();
        if (style.overflowX !== "visible") {
          left = Math.max(left, rectangle.left);
          right = Math.min(right, rectangle.right);
        }
        if (style.overflowY !== "visible") {
          top = Math.max(top, rectangle.top);
          bottom = Math.min(bottom, rectangle.bottom);
        }
      }
      return right > left && bottom > top;
    });
    if (!visible) continue;
    const source = (await element.getAttribute("src")) ?? "";
    if (!isGoogleMapEmbed(source) && !isGoogleMapEmbed(frame.url())) continue;
    await frame
      .waitForFunction(
        () => {
          if (!document.querySelector('[role="region"]')) return false;
          const tiles = [...document.images].filter((image) => {
            const bounds = image.getBoundingClientRect();
            return (
              image.width >= 128 &&
              image.height >= 128 &&
              bounds.right > 0 &&
              bounds.bottom > 0 &&
              bounds.left < innerWidth &&
              bounds.top < innerHeight
            );
          });
          const imagesReady = tiles.length > 0 && tiles.every((image) => image.complete && image.naturalWidth >= 128 && image.naturalHeight >= 128);
          const canvasReady = [...document.querySelectorAll("canvas")].some((canvas) => {
            const bounds = canvas.getBoundingClientRect();
            return bounds.width > 0 && bounds.height > 0 && canvas.width > 0 && canvas.height > 0;
          });
          return imagesReady || canvasReady;
        },
        null,
        { polling: 100, timeout: 15_000 },
      )
      .catch(() => {
        throw new Error("FUNCTION_PRESENTATION_EMBED_NOT_READY");
      });
    await page.evaluate(() => new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
  }
}
