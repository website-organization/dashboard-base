import type { Page } from "playwright";
import { inspectFunctionPage } from "./function-context.js";
import type { IterationArtifacts } from "./iteration-artifacts.js";
import { waitInspectionMedia } from "./inspection-media.js";
import { waitInspectionNavigation } from "./inspection-navigation.js";
import { waitPresentationReady } from "./presentation-ready.js";
import { waitVisibleEmbeddedFrames } from "./inspection-embedded-frames.js";
import { waitChangedContent } from "./inspection-changes.js";

export interface IterationCaseCapture {
  image: Awaited<ReturnType<IterationArtifacts["write"]>> | null;
  viewport: { width: number; height: number } | null;
  text: string;
}

export async function captureIterationCase(
  page: Page,
  width: number,
  artifacts: IterationArtifacts,
  errors: string[],
  changedSelectors?: string[],
): Promise<IterationCaseCapture> {
  const capture: IterationCaseCapture = { image: null, viewport: page.viewportSize(), text: "" };
  try {
    if (!changedSelectors) await waitInspectionMedia(page);
  } catch {
    errors.push("INSPECTION_PANORAMA_NOT_READY");
  }
  try {
    await waitInspectionNavigation(page);
    if (changedSelectors) {
      await waitChangedContent(page);
      const texts = await Promise.all(changedSelectors.map((selector) => page.locator("css=" + selector).allTextContents()));
      capture.text = texts.flat().join("\n");
    } else {
      await waitPresentationReady(page);
      await waitVisibleEmbeddedFrames(page);
      capture.text = await page.locator("body").innerText();
    }
    if (capture.text.length > 128_000) throw new Error("INSPECTION_TEXT_LIMIT");
    const image = await page.screenshot({ type: "jpeg", quality: 80, animations: "disabled" });
    capture.image = await artifacts.write(width, image);
    if (!changedSelectors) {
      const checks = await inspectFunctionPage(page);
      if (Object.values(checks).some((status) => status !== "PASSED")) errors.push("INSPECTION_STATE_CHECKS_FAILED");
    }
  } catch {
    capture.text = "";
    errors.push("INSPECTION_STATE_CAPTURE_FAILED");
  }
  return capture;
}
