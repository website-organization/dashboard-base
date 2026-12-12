import { checkStaticAliases } from "./static-aliases.js";
import { createHash } from "node:crypto";
import type { Page } from "playwright";
import { checkOriginalInformation } from "./function-information.js";
import type { FunctionPlanPayload } from "./function-plan.js";
import type { SourceFunctionView } from "./function-proof.js";
import type { SourceFunctionTask } from "./function-task.js";
import { PanoramaArtifacts } from "./panorama-artifacts.js";
import type { PresentationPage } from "./presentation-types.js";
import { recordInformationFailure, PresentationCaptureFailure, PresentationGeometryError } from "./presentation-failure.js";
import { preparePresentationLayout } from "./presentation-layout.js";
import { waitPresentationFrames, waitPresentationReady } from "./presentation-ready.js";
import { waitVisibleEmbeddedFrames } from "./inspection-embedded-frames.js";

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
  sampling = false,
  navigate = true,
): Promise<PresentationPage> {
  const destination = new URL(path, task.origin + "/").href;
  if (navigate) {
    const response = await page.goto(destination);
    if (response?.status() !== 200) throw new Error("FUNCTION_PRESENTATION_PAGE_UNAVAILABLE");
  }
  if (page.url() !== destination) throw new Error("FUNCTION_PRESENTATION_PAGE_UNAVAILABLE");
  await preparePresentationLayout(page);
  await waitPresentationReady(page, sampling ? "viewport" : "page");
  const geometry = await page.evaluate(() => ({ height: document.documentElement.scrollHeight, viewport: innerHeight, width: innerWidth }));
  const device = page.viewportSize();
  const differentViewport = geometry.width !== width || geometry.viewport !== 1000;
  const validDevice = device?.width === width && device.height === 1000;
  const invalidOriginal = !sampling && (differentViewport || geometry.height < 1000 || geometry.height > 24000);
  if (!validDevice || geometry.width < 1 || geometry.viewport < 1 || geometry.height < 1 || invalidOriginal)
    throw new PresentationGeometryError({
      actual_width: geometry.width,
      expected_width: width,
      actual_viewport_height: geometry.viewport,
      expected_viewport_height: 1000,
      actual_page_height: geometry.height,
      minimum_page_height: sampling ? 1 : 1000,
      maximum_page_height: sampling ? null : 24000,
    });
  const result: PresentationPage = { path, height: geometry.height, viewport_height: geometry.viewport, tiles: [] };
  if (differentViewport) result.layout_width = geometry.width;
  if (sampling && (differentViewport || geometry.height > 24000 || geometry.height < geometry.viewport)) result.sampled = true;
  remember?.(result);
  for (let desired = 0; ; desired += 800) {
    if (Date.parse(task.expires_at) <= Date.now() || result.tiles.length >= 32) throw new Error("FUNCTION_PRESENTATION_CAPTURE_LIMIT");
    const top = result.sampled ? 0 : Math.min(desired, geometry.height - geometry.viewport);
    const observed = await page.evaluate(async (position) => {
      scrollTo({ top: position, behavior: "instant" });
      await new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve())));
      return { top: scrollY, height: document.documentElement.scrollHeight, width: innerWidth };
    }, top);
    if (observed.top !== top || observed.height !== geometry.height || observed.width !== geometry.width || page.url() !== destination)
      throw new PresentationCaptureFailure({
        path,
        expected_top: top,
        actual_top: observed.top,
        expected_height: geometry.height,
        actual_height: observed.height,
        expected_width: geometry.width,
        actual_width: observed.width,
      });
    if (sampling && top > 0) await waitPresentationFrames(page, "viewport");
    await waitVisibleEmbeddedFrames(page);
    const content = await page.screenshot({ type: "jpeg", quality: 80, animations: "disabled" });
    result.tiles.push({ top, image: await artifacts.write(width, content) });
    if (result.sampled || top + geometry.viewport >= geometry.height) break;
  }
  await page.evaluate(() => scrollTo({ top: 0, behavior: "instant" }));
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
