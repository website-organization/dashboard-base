import { setTimeout } from "node:timers/promises";
import type { Locator, Page } from "playwright";

export async function stopPanoramaMotion(page: Page, root: Locator): Promise<void> {
  const canvas = root.locator("canvas");
  await canvas.scrollIntoViewIfNeeded();
  const bounds = await canvas.boundingBox();
  if (!bounds) throw new Error("FUNCTION_PANORAMA_STOP_TARGET_MISSING");
  for (const [horizontal, vertical] of [
    [0.9, 0.9],
    [0.1, 0.9],
    [0.9, 0.1],
    [0.1, 0.1],
    [0.5, 0.5],
  ]) {
    const point = { x: bounds.x + bounds.width * horizontal, y: bounds.y + bounds.height * vertical };
    if (
      !(await canvas.evaluate((element, point) => {
        const target = document.elementFromPoint(point.x, point.y);
        return target === element || (!!target?.matches(".pnlm-dragfix") && !!element.closest(".panorama-view")?.contains(target));
      }, point))
    )
      continue;
    if (await page.evaluate(() => matchMedia("(pointer: coarse)").matches)) {
      const session = await page.context().newCDPSession(page);
      let started = false;
      try {
        await session.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [point] });
        started = true;
        await setTimeout(180);
      } finally {
        if (started) await session.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
        await session.detach();
      }
    } else {
      await page.mouse.move(point.x, point.y);
      await page.mouse.down();
      try {
        await setTimeout(30);
      } finally {
        await page.mouse.up();
      }
    }
    return;
  }
  throw new Error("FUNCTION_PANORAMA_STOP_TARGET_COVERED");
}
