import { setTimeout } from "node:timers/promises";
import type { Locator } from "playwright";

export async function openStoppedPanoramaDialog(root: Locator, open: () => Promise<void>): Promise<void> {
  const page = root.page();
  await root.locator(".panorama-view").focus();
  await page.keyboard.down("ArrowRight");
  await page.keyboard.down("Shift");
  const position = async (): Promise<number[]> =>
    root.evaluate((element) => ["panoramaYaw", "panoramaPitch", "panoramaFov"].map((name) => Number((element as HTMLElement).dataset[name])));
  try {
    await setTimeout(80);
    await open();
    await root.locator("dialog[open]").waitFor({ state: "visible" });
    await setTimeout(50);
    const before = await position();
    await setTimeout(180);
    const after = await position();
    if (!before.every(Number.isFinite) || after.some((value, index) => !Number.isFinite(value) || Math.abs(value - before[index]) > 0.1))
      throw new Error("FUNCTION_PANORAMA_MODAL_CAMERA_MOVING");
  } finally {
    await page.keyboard.up("ArrowRight");
    await page.keyboard.up("Shift");
  }
}
