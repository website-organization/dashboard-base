import type { Page } from "playwright";
import type { IterationTask } from "./iteration-protocol.js";
import type { IterationArtifacts } from "./iteration-artifacts.js";
import type { PresentationPage } from "./presentation-types.js";

export async function waitChangedContent(page: Page): Promise<void> {
  await page.waitForFunction(() => {
    const root = document.getElementById("root");
    return document.readyState !== "loading" && (!root || root.firstElementChild !== null);
  });
  await page.evaluate(() => new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
}

export async function captureChangedPresentation(
  page: Page,
  path: string,
  task: IterationTask,
  width: number,
  artifacts: IterationArtifacts,
): Promise<PresentationPage> {
  const response = await page.goto(new URL(path, task.origin + "/").href, { waitUntil: "domcontentloaded" });
  if (!response || new URL(page.url()).origin !== task.origin) throw new Error("INSPECTION_PAGE_UNAVAILABLE");
  await waitChangedContent(page);
  const dimensions = await page.evaluate(() => ({ height: document.documentElement.scrollHeight, viewport: innerHeight }));
  const image = await artifacts.write(width, await page.screenshot({ type: "jpeg", quality: 80, animations: "disabled" }));
  return { path, sampled: true, height: dimensions.height, viewport_height: dimensions.viewport, tiles: [{ top: 0, image }] };
}
