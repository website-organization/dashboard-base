import { setTimeout } from "node:timers/promises";
import type { Locator, Page, Route } from "playwright";
import type { PanoramaContract, PanoramaLoadingProof } from "./panorama-types.js";
import { waitPanorama } from "./panorama-camera.js";

async function loadingPercent(root: Locator, expected: number, label: string): Promise<void> {
  const deadline = Date.now() + 5000;
  const view = root.locator(".panorama-view");
  while ((await view.getAttribute("data-panorama-download-percent")) !== String(expected)) {
    if (Date.now() > deadline) throw new Error("FUNCTION_PANORAMA_LOADING_PROGRESS");
    await setTimeout(25);
  }
  const progress = view.locator(".panorama-loading progress");
  const text = await view.locator(".panorama-loading span").textContent();
  if ((await progress.getAttribute("aria-label")) !== label || text !== `${label} ${String(expected)}%`)
    throw new Error("FUNCTION_PANORAMA_LOADING_LABEL");
  if ((await progress.evaluate((node: HTMLProgressElement) => node.value)) !== expected) throw new Error("FUNCTION_PANORAMA_LOADING_PROGRESS");
}

export async function panoramaLoading(
  page: Page,
  root: Locator,
  tour: PanoramaContract,
  images: Map<string, string>,
): Promise<PanoramaLoadingProof | undefined> {
  if (!tour.loading) return undefined;
  const initial = tour.scenes.find((scene) => scene.url === tour.initial);
  if (!initial) throw new Error("FUNCTION_PANORAMA_INITIAL_MISSING");
  await waitPanorama(root, tour.initial);
  const faces = new Set(initial.faces);
  const sources = new Set([...images].filter(([, digest]) => faces.has(digest)).map(([url]) => url));
  if (sources.size < 2 || sources.size > 6 || [...sources].some((url) => new URL(url).origin !== new URL(page.url()).origin))
    throw new Error("FUNCTION_PANORAMA_LOADING_RESOURCES");
  const pending = new Map<string, () => void>();
  let unblocking = false;
  const matcher = (url: URL): boolean => sources.has(url.href);
  const intercept = async (route: Route): Promise<void> => {
    if (!unblocking) {
      await new Promise<void>((resolve) => {
        pending.set(route.request().url(), resolve);
      });
    }
    await route.fallback();
  };
  await page.route(matcher, intercept);
  try {
    await page.reload({ waitUntil: "domcontentloaded" });
    const deadline = Date.now() + 10_000;
    while (pending.size !== sources.size) {
      if (Date.now() > deadline) throw new Error("FUNCTION_PANORAMA_LOADING_RESOURCES");
      await setTimeout(25);
    }
    const panel = root.locator(".panorama-loading");
    await panel.waitFor({ state: "visible" });
    await loadingPercent(root, 0, tour.loading.label);
    if ((await root.getAttribute("data-panorama-ready")) === "true") throw new Error("FUNCTION_PANORAMA_LOADING_PREMATURE");
    const percentages = [0];
    const releases = [...pending.values()];
    for (const [index, release] of releases.entries()) {
      if (index === releases.length - 1) {
        await setTimeout(100);
        if ((await root.getAttribute("data-panorama-ready")) === "true") throw new Error("FUNCTION_PANORAMA_LOADING_PREMATURE");
      }
      release();
      const expected = Math.floor(((index + 1) * 100) / releases.length);
      if (expected === 100) await waitPanorama(root, tour.initial);
      await loadingPercent(root, expected, tour.loading.label);
      percentages.push(expected);
      if (index === 0) {
        await panel.locator("button").click();
        if (await panel.isVisible()) throw new Error("FUNCTION_PANORAMA_LOADING_CLOSE");
      }
    }
    if (await panel.isVisible()) throw new Error("FUNCTION_PANORAMA_LOADING_CLOSE");
    return { label: tour.loading.label, scene: tour.initial, percentages, closed: true, completion_after_resources: true };
  } finally {
    unblocking = true;
    for (const release of pending.values()) release();
    await page.waitForLoadState("load", { timeout: 5000 }).catch(() => undefined);
    await page.unroute(matcher, intercept);
  }
}
