import { setTimeout } from "node:timers/promises";
import type { Locator, Page } from "playwright";
import { performFunctionGesture } from "./function-gestures.js";
import { aimPanorama, normalizedYaw, panoramaPosition, waitPanorama } from "./panorama-camera.js";
import type { PanoramaContract, PanoramaSceneContract } from "./panorama-types.js";
import { stopPanoramaMotion } from "./panorama-motion.js";
import { originalPanoramaFovBounds } from "./panorama-limits.js";

export async function choosePanorama(page: Page, root: Locator, tour: PanoramaContract, scene: PanoramaSceneContract): Promise<void> {
  const motion = root.locator('[data-panorama-action="motion"]');
  if ((await motion.count()) === 1 && (await motion.getAttribute("aria-pressed")) === "true") await motion.click();
  const buttons = await root.locator("button[data-panorama-scene]").all();
  const matches: Locator[] = [];
  for (const button of buttons) if ((await button.getAttribute("data-panorama-scene")) === scene.url) matches.push(button);
  if (matches.length === 1) await matches[0].click();
  else if (tour.scenes.length === 1 && scene.url === tour.initial && tour.navigation.length === 0) {
    const reset = root.locator('[data-panorama-action="reset"]');
    if ((await reset.count()) === 1) await reset.click();
    else await page.reload();
  } else throw new Error("FUNCTION_PANORAMA_SCENE_CONTROL_MISSING");
  await waitPanorama(root, scene.url);
  const actual = await panoramaPosition(root, scene, true);
  if (
    Math.abs(normalizedYaw(actual.pose.yaw + scene.camera.start.pan)) > 0.3 ||
    Math.abs(actual.pose.pitch - scene.camera.start.tilt) > 0.3 ||
    Math.abs(actual.fov - scene.camera.start.fov) > 0.3
  )
    throw new Error("FUNCTION_PANORAMA_ORIGINAL_START_CHANGED");
  if (scene.control.lockedmouse !== "1") await stopPanoramaMotion(page, root);
}

export async function panoramaZoom(root: Locator, scene: PanoramaSceneContract, minimum: boolean): Promise<void> {
  const rectangle = await root.locator("canvas").boundingBox();
  if (!rectangle) throw new Error("FUNCTION_PANORAMA_POSITION");
  const limits = originalPanoramaFovBounds(scene, rectangle.width, rectangle.height);
  const steps = Math.ceil((scene.camera.max.fov - scene.camera.min.fov) / 10) + 2;
  const button = root.locator(`[data-panorama-action="${minimum ? "zoom-in" : "zoom-out"}"]`);
  for (let index = 0; index < steps; index++) await button.click();
  const fov = (await panoramaPosition(root, scene)).fov;
  if (Math.abs(fov - (minimum ? limits.min : limits.max)) > 0.3) throw new Error("FUNCTION_PANORAMA_ZOOM_LIMIT_CHANGED");
}

export async function panoramaPointer(page: Page, root: Locator, scene: PanoramaSceneContract): Promise<string> {
  const before = (await panoramaPosition(root, scene)).pose;
  await performFunctionGesture(page, root.locator(".panorama-view"), "drag", "40,50,70,60");
  await setTimeout(100);
  let after = (await panoramaPosition(root, scene)).pose;
  if (scene.control.lockedmouse !== "1" && Math.abs(normalizedYaw(after.yaw - before.yaw)) < 1 && Math.abs(after.pitch - before.pitch) < 1) {
    await performFunctionGesture(page, root.locator(".panorama-view"), "drag", "60,50,30,40");
    await setTimeout(100);
    after = (await panoramaPosition(root, scene)).pose;
  }
  const changed = Math.abs(normalizedYaw(after.yaw - before.yaw)) > 1 || Math.abs(after.pitch - before.pitch) > 1;
  if (changed === (scene.control.lockedmouse === "1")) throw new Error("FUNCTION_PANORAMA_POINTER_CHANGED");
  return scene.control.lockedmouse === "1" ? "LOCKED" : "PASSED";
}

export async function panoramaKeyboard(page: Page, root: Locator, scene: PanoramaSceneContract): Promise<string> {
  const view = root.locator(".panorama-view");
  await view.focus();
  if (!(await view.evaluate((element) => element === document.activeElement))) throw new Error("FUNCTION_PANORAMA_KEYBOARD_FOCUS_MISSING");
  const before = (await panoramaPosition(root, scene)).pose;
  await page.keyboard.down("ArrowRight");
  try {
    await setTimeout(250);
  } finally {
    await page.keyboard.up("ArrowRight");
  }
  if (scene.control.lockedmouse !== "1") await stopPanoramaMotion(page, root);
  await setTimeout(100);
  const after = (await panoramaPosition(root, scene)).pose;
  const changed = Math.abs(normalizedYaw(after.yaw - before.yaw)) > 0.5;
  if (changed === (scene.control.lockedkeyboard === "1")) throw new Error("FUNCTION_PANORAMA_KEYBOARD_CHANGED");
  return scene.control.lockedkeyboard === "1" ? "LOCKED" : "PASSED";
}

export async function panoramaWheel(page: Page, root: Locator, scene: PanoramaSceneContract): Promise<string> {
  const before = (await panoramaPosition(root, scene)).fov;
  const direction = before > scene.camera.min.fov + 1 ? -300 : 300;
  await performFunctionGesture(page, root.locator(".panorama-view"), "wheel", String(direction));
  await setTimeout(200);
  if (scene.control.lockedmouse !== "1") await stopPanoramaMotion(page, root);
  const after = (await panoramaPosition(root, scene)).fov;
  const changed = Math.abs(after - before) > 0.5;
  if (changed === (scene.control.lockedwheel === "1")) throw new Error("FUNCTION_PANORAMA_WHEEL_CHANGED");
  return scene.control.lockedwheel === "1" ? "LOCKED" : "PASSED";
}

export async function panoramaHotspot(
  page: Page,
  root: Locator,
  scene: PanoramaSceneContract,
  index: number,
  images: Map<string, string>,
): Promise<"pointer" | "keyboard"> {
  const hotspot = scene.hotspots[index];
  await panoramaZoom(root, scene, true);
  await aimPanorama(page, root, scene, normalizedYaw(-hotspot.pan), hotspot.tilt);
  const target = root.locator(`[data-panorama-hotspot="${index}"]`);
  if ((await target.count()) !== 1 || !(await target.isVisible())) throw new Error("FUNCTION_PANORAMA_HOTSPOT_MISSING");
  if (hotspot.appearance) {
    const image = target.locator("img");
    if ((await image.count()) !== 1) throw new Error("FUNCTION_PANORAMA_HOTSPOT_IMAGE");
    const actual = await image.evaluate((node) => {
      if (!(node instanceof HTMLImageElement)) throw new Error("FUNCTION_PANORAMA_HOTSPOT_IMAGE");
      return { url: node.currentSrc, width: node.naturalWidth, height: node.naturalHeight };
    });
    const bounds = await target.boundingBox();
    const pixels = await image.boundingBox();
    if (
      images.get(actual.url) !== hotspot.appearance.sha256 ||
      actual.width !== hotspot.appearance.width ||
      actual.height !== hotspot.appearance.height ||
      !bounds ||
      bounds.width < 44 ||
      bounds.height < 44 ||
      !pixels ||
      pixels.width > actual.width + 0.1 ||
      pixels.height > actual.height + 0.1
    )
      throw new Error("FUNCTION_PANORAMA_HOTSPOT_APPEARANCE");
  }
  try {
    await target.click({ timeout: 2000 });
    return "pointer";
  } catch {
    await target.focus();
    if (!(await target.evaluate((element) => element === document.activeElement))) throw new Error("FUNCTION_PANORAMA_HOTSPOT_INACCESSIBLE");
    await target.press("Enter");
    return "keyboard";
  }
}
