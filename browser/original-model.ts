import { setTimeout } from "node:timers/promises";
import type { Locator, Page } from "playwright";
import { modelCanvasFrame } from "./model-canvas-frame.js";
import { modelCameraReading } from "./model-camera-reading.js";
import { performFunctionGesture } from "./function-gestures.js";
import type { OriginalAuditPayload, OriginalAuditView } from "./original-types.js";
import type { PanoramaArtifacts } from "./panorama-artifacts.js";

type Frame = Awaited<ReturnType<PanoramaArtifacts["write"]>>;
export interface ModelObservation {
  frames: Frame[];
  compositor: Frame;
  camera: Awaited<ReturnType<typeof modelCameraReading>>[];
  bounds: number[];
  info: string;
  links: string[];
  closed: boolean;
}

async function pinch(page: Page, canvas: Locator): Promise<void> {
  const box = await canvas.boundingBox();
  if (!box) throw new Error("ORIGINAL_MODEL_CANVAS");
  const x = box.x + box.width / 2;
  const y = box.y + box.height / 2;
  const touches = (size: number) => [1, 2].map((id) => ({ id, x: x + (id === 1 ? -1 : 1) * box.width * size, y }));
  const session = await page.context().newCDPSession(page);
  try {
    await session.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: touches(0.09) });
    for (const spread of [0.1, 0.11, 0.12]) await session.send("Input.dispatchTouchEvent", { type: "touchMove", touchPoints: touches(spread) });
    await session.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
  } finally {
    await session.detach();
  }
}

async function panel(page: Page, name: RegExp, mobile: boolean): Promise<{ text: string; links: string[]; closed: boolean }> {
  const trigger = page.getByRole("button", { name }).or(page.getByTitle(name)).first();
  const empty = { text: "", links: [], closed: false };
  if (!(await trigger.isVisible())) return empty;
  const click = async (node: Locator): Promise<void> => {
    if (mobile) await node.tap({ timeout: 3000 });
    else await node.click({ timeout: 3000 });
  };
  await click(trigger);
  const close = page.locator('button.ov-side-xbtn, [role="dialog"] button[aria-label*="close" i]').filter({ visible: true }).first();
  if (!(await close.isVisible())) return empty;
  const contents = await close.evaluate((button) => {
    let node = button.parentElement;
    while (node && node !== document.body && !(node.innerText.trim() && node.getBoundingClientRect().width > 60)) node = node.parentElement;
    if (!node || node === document.body) return { text: "", links: [] };
    const links = [...node.querySelectorAll<HTMLAnchorElement>("a[href]")].map((link) => link.href);
    return { text: node.innerText.trim().slice(0, 32000), links };
  });
  await click(close);
  await close.waitFor({ state: "hidden", timeout: 3000 }).catch(() => undefined);
  return { ...contents, closed: !(await close.isVisible()) };
}

export async function originalModel(
  page: Page,
  width: number,
  models: NonNullable<OriginalAuditPayload["models"]>,
  requests: OriginalAuditView["requests"],
  artifacts: PanoramaArtifacts,
): Promise<ModelObservation | undefined> {
  if (!models.every((model) => requests.some((entry) => entry.url === model.url && entry.sha256 === model.sha256 && entry.status === "ARCHIVED")))
    return undefined;
  const canvas = page.locator("canvas:visible").first();
  if (!(await canvas.isVisible())) return undefined;
  await page.bringToFront();
  const ready = await page
    .waitForFunction(() => !document.documentElement.classList.contains("loader-show"), null, { timeout: 12000 })
    .catch(() => null);
  if (!ready) return undefined;
  await ready.dispose();
  const box = await canvas.boundingBox();
  if (!box) return undefined;
  const hasRedraw = await page.evaluate(() => {
    const host = window as Window & { c4g?: { camera_3d?: { position?: unknown } } };
    return Boolean(host.c4g?.camera_3d?.position);
  });
  const frame = async (): Promise<Frame> => {
    const pixels = hasRedraw ? await modelCanvasFrame(canvas, width) : await page.screenshot({ type: "jpeg", quality: 80, animations: "disabled" });
    return artifacts.write(width, pixels);
  };
  const compositor = await artifacts.write(width, await page.screenshot({ type: "jpeg", quality: 80, animations: "disabled" }));
  const frames = [await frame()];
  const camera = [await modelCameraReading(page)];
  await setTimeout(250);
  frames.push(await frame());
  await performFunctionGesture(page, canvas, "drag", "45,42,68,48");
  await setTimeout(600);
  frames.push(await frame());
  await setTimeout(250);
  frames.push(await frame());
  camera.push(await modelCameraReading(page));
  if (width === 390) await pinch(page, canvas);
  else await performFunctionGesture(page, canvas, "wheel", "-280");
  await setTimeout(600);
  frames.push(await frame());
  camera.push(await modelCameraReading(page));
  const info = await panel(page, /^(infos?|information|details)$/i, width === 390);
  const menu = await panel(page, /^(models?|modelle|modèles|modelos)$/i, width === 390);
  const bounds = [box.x, box.y, box.width, box.height];
  return { frames, compositor, camera, bounds, info: info.text, links: menu.links, closed: info.closed && menu.closed };
}
