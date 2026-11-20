import type { Page } from "playwright";
import { originalPanoramaInput } from "./original-panorama-input.js";
import type {
  OriginalPanoramaCamera,
  OriginalPanoramaEvent,
  OriginalPanoramaObservation,
  OriginalPanoramaPlayer,
} from "./original-panorama-types.js";

async function originalCamera(page: Page): Promise<OriginalPanoramaCamera> {
  const value = await page.evaluate(() => {
    const player = (window as unknown as { pano: OriginalPanoramaPlayer }).pano;
    return { pan: player.getPan(), tilt: player.getTilt(), fov: player.getFov() };
  });
  if (Object.values(value).some((number) => !Number.isFinite(number))) throw new Error("ORIGINAL_PANORAMA_CAMERA_INVALID");
  return value;
}

export async function originalPanorama(page: Page, width: number): Promise<OriginalPanoramaObservation | undefined> {
  const supported = await page.evaluate(() => {
    const candidate = (window as unknown as Record<string, unknown>).pano;
    if (!candidate || typeof candidate !== "object") return false;
    return ["getPan", "getTilt", "getFov", "setPan", "setTilt", "setFov", "stopAutorotate"].every(
      (name) => typeof (candidate as Record<string, unknown>)[name] === "function",
    );
  });
  if (!supported) return undefined;
  await page.waitForFunction(() => (window as unknown as { pano: OriginalPanoramaPlayer }).pano.isLoaded, null, { timeout: 20_000 });
  const events: OriginalPanoramaEvent[] = [];
  const capture = async (phase: string): Promise<void> => {
    events.push({ phase, at: Date.now(), camera: await originalCamera(page) });
  };
  await capture("LOADED");
  await page.waitForTimeout(1000);
  await capture("AUTOROTATION");
  const bounds = await page.locator("canvas").first().boundingBox();
  if (!bounds || bounds.width < 180 || bounds.height < 100) throw new Error("ORIGINAL_PANORAMA_CANVAS_MISSING");
  const x = bounds.x + bounds.width / 2;
  const y = bounds.y + bounds.height / 2;
  await originalPanoramaInput(page, width, x, y, capture);
  await page.waitForTimeout(5700);
  await capture("AUTOROTATION_RESTART");
  await page.evaluate(() => (window as unknown as { pano: OriginalPanoramaPlayer }).pano.stopAutorotate());
  await capture("KEYBOARD_BEFORE");
  await page.keyboard.down("ArrowRight");
  await page.waitForTimeout(350);
  await page.keyboard.up("ArrowRight");
  await page.waitForTimeout(250);
  await capture("KEYBOARD_RIGHT");
  await page.mouse.move(x, y);
  await capture("WHEEL_BEFORE");
  await page.mouse.wheel(0, 100);
  await page.waitForTimeout(400);
  await capture("WHEEL_POSITIVE");
  await page.reload({ waitUntil: "load", timeout: 30_000 });
  await page.waitForFunction(() => (window as unknown as { pano: OriginalPanoramaPlayer }).pano.isLoaded, null, { timeout: 20_000 });
  await page.evaluate(() => (window as unknown as { pano: OriginalPanoramaPlayer }).pano.stopAutorotate());
  const limits: OriginalPanoramaObservation["limits"] = [];
  for (const fov of [1, 179]) {
    await page.evaluate((value) => (window as unknown as { pano: OriginalPanoramaPlayer }).pano.setFov(value), fov);
    await page.waitForTimeout(150);
    for (const tilt of [-89, 89]) {
      await page.evaluate((value) => (window as unknown as { pano: OriginalPanoramaPlayer }).pano.setTilt(value), tilt);
      await page.waitForTimeout(150);
      limits.push({ requested_fov: fov, requested_tilt: tilt, camera: await originalCamera(page) });
    }
  }
  await page.evaluate(() => {
    const player = (window as unknown as { pano: OriginalPanoramaPlayer }).pano;
    player.setPan(0);
    player.setTilt(0);
    player.setFov(80);
  });
  await page.mouse.click(x, y, { button: "right" });
  await page.waitForTimeout(100);
  const about = (await page.locator("#about").isVisible())
    ? await page.locator("#about").evaluate((node) => ({
        text: (node.textContent ?? "").slice(0, 8192),
        links: [...node.querySelectorAll<HTMLAnchorElement>("a")].map((link) => ({ text: link.textContent ?? "", url: link.href })),
      }))
    : null;
  return { policy: 1, provider: "PANO2VR", events, limits, about };
}
