import type { Locator, Page } from "playwright";
import { setTimeout } from "node:timers/promises";

export async function gestureRegion(page: Page, target: Locator) {
  await target.scrollIntoViewIfNeeded();
  const bounds = await target.boundingBox();
  const viewport = page.viewportSize();
  if (!bounds || !viewport || bounds.width < 64 || bounds.height < 64) throw new Error("FUNCTION_GESTURE_UNAVAILABLE");
  for (const element of await page.locator("iframe").all()) {
    const frameBounds = await element.boundingBox();
    if (!frameBounds) continue;
    const overlap = Math.max(0, Math.min(bounds.x + bounds.width, frameBounds.x + frameBounds.width) - Math.max(bounds.x, frameBounds.x));
    const vertical = Math.max(0, Math.min(bounds.y + bounds.height, frameBounds.y + frameBounds.height) - Math.max(bounds.y, frameBounds.y));
    if (overlap * vertical < bounds.width * bounds.height * 0.8) continue;
    const frame = await element.contentFrame().locator("body").elementHandle();
    if (!frame) throw new Error("FUNCTION_GESTURE_UNAVAILABLE");
    try {
      await frame.waitForElementState("visible", { timeout: 5000 });
      const owner = await frame.ownerFrame();
      if (!owner) throw new Error("FUNCTION_GESTURE_UNAVAILABLE");
      await owner.waitForFunction(
        () =>
          [...document.querySelectorAll("canvas, img")].some((node) => {
            const box = node.getBoundingClientRect();
            return (
              box.width > 64 &&
              box.height > 64 &&
              (node instanceof HTMLCanvasElement
                ? node.width > 64 && node.height > 64
                : node instanceof HTMLImageElement && node.complete && node.naturalWidth > 64)
            );
          }),
        null,
        { timeout: 5000 },
      );
    } finally {
      await frame.dispose();
    }
  }
  const x = Math.max(0, bounds.x + bounds.width * 0.2);
  const y = Math.max(0, bounds.y + bounds.height * 0.2);
  const width = Math.min(bounds.width * 0.6, viewport.width - x);
  const height = Math.min(bounds.height * 0.6, viewport.height - y);
  if (width < 32 || height < 32) throw new Error("FUNCTION_GESTURE_UNAVAILABLE");
  return { x, y, width, height };
}

export async function gesturePixels(page: Page, region: { x: number; y: number; width: number; height: number }): Promise<number[]> {
  const content = await page.screenshot({ type: "png", clip: region, animations: "disabled" });
  return page.evaluate(async (encoded) => {
    const bytes = Uint8Array.from(atob(encoded), (value) => value.charCodeAt(0));
    const image = await createImageBitmap(new Blob([bytes], { type: "image/png" }));
    try {
      const canvas = document.createElement("canvas");
      canvas.width = canvas.height = 64;
      const context = canvas.getContext("2d");
      if (!context) throw new Error("FUNCTION_GESTURE_UNAVAILABLE");
      context.drawImage(image, 0, 0, 64, 64);
      return [...context.getImageData(0, 0, 64, 64).data];
    } finally {
      image.close();
    }
  }, content.toString("base64"));
}

export function gestureDifference(before: number[], after: number[]): number {
  let changed = 0;
  for (let index = 0; index < before.length; index += 4) {
    if (Math.max(...[0, 1, 2].map((offset) => Math.abs(before[index + offset] - after[index + offset]))) > 20) changed++;
  }
  return changed / (before.length / 4);
}

export async function stableGesturePixels(page: Page, region: Awaited<ReturnType<typeof gestureRegion>>): Promise<number[]> {
  let previous = await gesturePixels(page, region);
  for (let attempt = 0; attempt < 12; attempt++) {
    await setTimeout(250);
    const current = await gesturePixels(page, region);
    if (gestureDifference(previous, current) < 0.005) return current;
    previous = current;
  }
  throw new Error("FUNCTION_GESTURE_UNSTABLE");
}
