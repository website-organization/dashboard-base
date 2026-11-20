import type { Page } from "playwright";

export async function originalPanoramaInput(
  page: Page,
  width: number,
  x: number,
  y: number,
  capture: (phase: string) => Promise<void>,
): Promise<void> {
  if (width === 390) {
    const session = await page.context().newCDPSession(page);
    const point = (id: number, left: number) => ({ id, x: left, y, radiusX: 1, radiusY: 1, force: 1 });
    try {
      await session.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [point(1, x - 45), point(2, x + 45)] });
      await capture("PINCH_START");
      for (let step = 1; step <= 8; step++)
        await session.send("Input.dispatchTouchEvent", {
          type: "touchMove",
          touchPoints: [point(1, x - 45 - step * 5), point(2, x + 45 + step * 5)],
        });
      await page.waitForTimeout(250);
      await capture("PINCH_SPREAD");
      await session.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [point(1, x - 85)] });
      await capture("ONE_FINGER_REMAINS");
      await page.waitForTimeout(5600);
      await capture("ONE_FINGER_HELD_AFTER_DELAY");
      await session.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
      await capture("ALL_FINGERS_RELEASED");
    } finally {
      await session.detach();
    }
  } else {
    await page.mouse.move(x, y);
    await page.mouse.down();
    try {
      await page.mouse.move(x + 60, y, { steps: 8 });
      await capture("DRAG_HELD");
      await page.waitForTimeout(5600);
      await capture("DRAG_HELD_AFTER_DELAY");
    } finally {
      await page.mouse.up();
    }
    await capture("DRAG_RELEASED");
  }
}
