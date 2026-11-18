import type { Locator, Page } from "playwright";
import { setTimeout } from "node:timers/promises";

export function interactionNumbers(value: string, count: number, minimum: number, maximum: number): number[] {
  const parts = value.split(",");
  if (parts.length !== count || parts.some((part) => !/^-?(?:0|[1-9][0-9]{0,8})(?:\.[0-9]{1,6})?$/.test(part.trim())))
    throw new Error("FUNCTION_INTERACTION_NUMBERS");
  const numbers = parts.map(Number);
  if (numbers.some((number) => !Number.isFinite(number) || number < minimum || number > maximum)) throw new Error("FUNCTION_INTERACTION_RANGE");
  return numbers;
}

export function validateNumericInteraction(kind: string, value: string): void {
  if (kind === "drag") {
    const [startX, startY, endX, endY] = interactionNumbers(value, 4, 1, 99);
    if (Math.hypot(endX - startX, endY - startY) < 5) throw new Error("FUNCTION_INTERACTION_MOVEMENT");
  } else if (kind === "wheel") {
    if (!/^-?[1-9][0-9]{0,2}$/.test(value) || Math.abs(Number(value)) > 600) throw new Error("FUNCTION_INTERACTION_WHEEL");
  } else if (kind === "range") {
    const [minimum, maximum] = interactionNumbers(value, 2, -999_999_999, 999_999_999);
    if (minimum > maximum) throw new Error("FUNCTION_INTERACTION_RANGE_ORDER");
  } else if (kind === "resize") {
    const [width, height] = interactionNumbers(value, 2, 320, 1920);
    if (!Number.isInteger(width) || !Number.isInteger(height) || height > 1440) throw new Error("FUNCTION_INTERACTION_VIEWPORT");
  } else if (kind === "size") {
    const [minimumWidth, maximumWidth, minimumHeight, maximumHeight] = interactionNumbers(value, 4, 1, 4096);
    if (minimumWidth > maximumWidth || minimumHeight > maximumHeight) throw new Error("FUNCTION_INTERACTION_SIZE_ORDER");
  }
}

export async function performFunctionGesture(page: Page, target: Locator, kind: string, value: string): Promise<void> {
  validateNumericInteraction(kind, value);
  await target.scrollIntoViewIfNeeded();
  const bounds = await target.boundingBox();
  if (!bounds || bounds.width < 1 || bounds.height < 1) throw new Error("FUNCTION_GESTURE_TARGET_MISSING");
  if (kind === "wheel") {
    await page.mouse.move(bounds.x + bounds.width / 2, bounds.y + bounds.height / 2);
    await page.mouse.wheel(0, Number(value));
    return;
  }
  const [startX, startY, endX, endY] = interactionNumbers(value, 4, 1, 99);
  const point = (fraction: number): { x: number; y: number } => ({
    x: bounds.x + (bounds.width * (startX + fraction * (endX - startX))) / 100,
    y: bounds.y + (bounds.height * (startY + fraction * (endY - startY))) / 100,
  });
  const first = point(0);
  if (await page.evaluate(() => matchMedia("(pointer: coarse)").matches)) {
    const session = await page.context().newCDPSession(page);
    let started = false;
    try {
      await session.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [first] });
      started = true;
      for (let index = 1; index <= 12; index++)
        await session.send("Input.dispatchTouchEvent", { type: "touchMove", touchPoints: [point(index / 12)] });
    } finally {
      if (started) {
        await setTimeout(180);
        await session.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
      }
      await session.detach();
    }
  } else {
    await page.mouse.move(first.x, first.y);
    await page.mouse.down();
    try {
      const last = point(1);
      await page.mouse.move(last.x, last.y, { steps: 12 });
    } finally {
      await setTimeout(30);
      await page.mouse.up();
    }
  }
}
