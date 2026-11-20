import type { Locator, Page } from "playwright";
import { setTimeout } from "node:timers/promises";
import type { PanoramaContract } from "./panorama-types.js";
import { panoramaExternalDestination } from "./panorama-external.js";
import { openStoppedPanoramaDialog } from "./panorama-dialog-motion.js";

const normalize = (value: string): string => value.normalize("NFKC").replace(/\s+/gu, " ").trim();

export async function panoramaInformation(root: Locator, tour: PanoramaContract, images: Map<string, string>): Promise<"PASSED" | "NOT_REQUIRED"> {
  if (!tour.information.texts.length && !tour.information.images.length && !tour.information.links.length) return "NOT_REQUIRED";
  const action = root.locator('[data-panorama-action="information"]');
  await openStoppedPanoramaDialog(root, () => action.click());
  const dialog = root.locator("dialog[open]");
  await dialog.waitFor({ state: "visible" });
  const text = normalize(await dialog.innerText());
  if (tour.information.texts.some((original) => !text.includes(normalize(original)))) throw new Error("FUNCTION_PANORAMA_INFORMATION_MISSING");
  const visibleImages = await dialog
    .locator("img")
    .evaluateAll((nodes) =>
      nodes
        .filter(
          (node) =>
            node instanceof HTMLImageElement &&
            node.getBoundingClientRect().width > 0 &&
            node.getBoundingClientRect().height > 0 &&
            getComputedStyle(node).visibility === "visible",
        )
        .map((node) => (node as HTMLImageElement).currentSrc),
    );
  const contents = new Set(visibleImages.map((url) => images.get(url)));
  if (tour.information.images.some((digest) => !contents.has(digest))) throw new Error("FUNCTION_PANORAMA_INFORMATION_IMAGE_MISSING");
  for (const expected of tour.information.links) {
    const links = await dialog.locator("a[href]").all();
    const matching: Locator[] = [];
    for (const link of links)
      if ((await link.getAttribute("href")) === expected.url && normalize(await link.innerText()) === normalize(expected.text)) matching.push(link);
    if (matching.length !== 1) throw new Error("FUNCTION_PANORAMA_INFORMATION_LINK_MISSING");
    await panoramaExternalDestination(root.page(), matching[0], new URL(expected.url).href);
  }
  await dialog.locator("button").click();
  await dialog.waitFor({ state: "hidden" });
  return "PASSED";
}

export async function panoramaNavigation(page: Page, root: Locator, tour: PanoramaContract): Promise<string[]> {
  const result: string[] = [];
  for (const expected of tour.navigation) {
    const elements = await root.locator(expected.scene === null ? "a[href]" : "button[data-panorama-scene]").all();
    const matching: Locator[] = [];
    for (const element of elements) {
      const target = await element.getAttribute(expected.scene === null ? "href" : "data-panorama-scene");
      if (target === (expected.scene ?? expected.url)) matching.push(element);
    }
    if (matching.length !== 1 || normalize(await matching[0].innerText()) !== normalize(expected.label))
      throw new Error("FUNCTION_PANORAMA_ORIGINAL_NAVIGATION_CHANGED");
    if (expected.scene !== null) continue;
    const destination = new URL(expected.url ?? "").href;
    await panoramaExternalDestination(page, matching[0], destination);
    result.push(destination);
  }
  return result;
}

export async function panoramaFullscreen(page: Page, root: Locator): Promise<void> {
  const action = root.locator('[data-panorama-action="fullscreen"]');
  await action.click();
  const deadline = Date.now() + 5000;
  while (!(await root.evaluate((element) => document.fullscreenElement === element))) {
    if (Date.now() > deadline) throw new Error("FUNCTION_PANORAMA_FULLSCREEN_MISSING");
    await setTimeout(50);
  }
  await action.click();
  await page.waitForFunction(() => document.fullscreenElement === null);
}
