import { checkStaticAliases } from "./static-aliases.js";
import { createHash } from "node:crypto";
import type { Page } from "playwright";
import { checkOriginalInformation } from "./function-information.js";
import type { FunctionPlanPayload } from "./function-plan.js";
import type { SourceFunctionView } from "./function-proof.js";
import type { SourceFunctionTask } from "./function-task.js";
import { PanoramaArtifacts } from "./panorama-artifacts.js";
import type { PresentationPage } from "./presentation-types.js";
import { recordInformationFailure, PresentationCaptureFailure } from "./presentation-failure.js";
import { waitPresentationReady } from "./presentation-ready.js";

export function presentationIdentifier(identifier: string): string {
  return createHash("sha256")
    .update(identifier + ":presentation")
    .digest("hex")
    .slice(0, 32);
}

export async function capturePresentation(
  page: Page,
  path: string,
  task: Pick<SourceFunctionTask, "origin" | "expires_at">,
  width: number,
  artifacts: Pick<PanoramaArtifacts, "write">,
  remember?: (result: PresentationPage) => void,
): Promise<PresentationPage> {
  const destination = new URL(path, task.origin + "/").href;
  const response = await page.goto(destination);
  if (response?.status() !== 200 || page.url() !== destination) throw new Error("FUNCTION_PRESENTATION_PAGE_UNAVAILABLE");
  await page.evaluate(async () => {
    await document.fonts.ready;
    for (let top = 0; top < Math.min(document.documentElement.scrollHeight, 24000); top += innerHeight) {
      scrollTo(0, top);
      await new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve())));
    }
    scrollTo(0, 0);
  });
  await waitPresentationReady(page);
  const geometry = await page.evaluate(() => ({ height: document.documentElement.scrollHeight, viewport: innerHeight, width: innerWidth }));
  if (geometry.width !== width || geometry.viewport !== 1000 || geometry.height < 1000 || geometry.height > 24000)
    throw new Error("FUNCTION_PRESENTATION_GEOMETRY");
  const result: PresentationPage = { path, height: geometry.height, viewport_height: geometry.viewport, tiles: [] };
  remember?.(result);
  for (let desired = 0; ; desired += 800) {
    if (Date.parse(task.expires_at) <= Date.now() || result.tiles.length >= 32) throw new Error("FUNCTION_PRESENTATION_CAPTURE_LIMIT");
    const top = Math.min(desired, geometry.height - geometry.viewport);
    const observed = await page.evaluate(async (position) => {
      scrollTo(0, position);
      await new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve())));
      return { top: scrollY, height: document.documentElement.scrollHeight, width: innerWidth };
    }, top);
    if (observed.top !== top || observed.height !== geometry.height || observed.width !== width || page.url() !== destination)
      throw new PresentationCaptureFailure({
        path,
        expected_top: top,
        actual_top: observed.top,
        expected_height: geometry.height,
        actual_height: observed.height,
        expected_width: width,
        actual_width: observed.width,
      });
    const content = await page.screenshot({ type: "jpeg", quality: 80, animations: "disabled" });
    result.tiles.push({ top, image: await artifacts.write(width, content) });
    if (top + geometry.viewport >= geometry.height) break;
  }
  await page.evaluate(() => scrollTo(0, 0));
  return result;
}

export async function inspectOriginalPresentation(
  page: Page,
  task: SourceFunctionTask,
  payload: FunctionPlanPayload,
  view: SourceFunctionView,
  images: Map<string, string>,
  directory?: string,
): Promise<void> {
  try {
    if (payload.information.aliases) await checkStaticAliases(page, task, payload.path, payload.information.aliases);
  } catch (error) {
    recordInformationFailure(view, error);
  }
  try {
    await checkOriginalInformation(page, task.origin, payload.information, images);
  } catch (error) {
    recordInformationFailure(view, error);
  }
  if (!payload.presentation) return;
  if (!directory) throw new Error("FUNCTION_PRESENTATION_ARTIFACTS_MISSING");
  const artifacts = new PanoramaArtifacts(directory, presentationIdentifier(task.id));
  view.presentation = [];
  const paths = payload.presentation.paths ?? payload.information.paths;
  for (const path of paths) {
    try {
      await capturePresentation(page, path, task, view.width, artifacts, (result) => view.presentation?.push(result));
    } catch (error) {
      const partial = view.presentation.find((target) => target.path === path);
      if (partial) partial.capture_error = error instanceof Error ? error.message.slice(0, 2000) : "FUNCTION_PRESENTATION_CAPTURE_FAILED";
      recordInformationFailure(view, error);
    }
  }
}
