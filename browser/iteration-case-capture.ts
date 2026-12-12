import type { Page } from "playwright";
import { recordInspectionLayout } from "./layout.js";
import type { IterationArtifacts } from "./iteration-artifacts.js";
import { waitInspectionMedia } from "./inspection-media.js";
import { waitInspectionNavigation } from "./inspection-navigation.js";
import { waitPresentationReady } from "./presentation-ready.js";
import { waitVisibleEmbeddedFrames } from "./inspection-embedded-frames.js";
import { waitChangedContent } from "./inspection-changes.js";
import { inspectionDiagnostic, type InspectionDiagnostic } from "./inspection-diagnostics.js";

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
  diagnostics: InspectionDiagnostic[] = [],
): Promise<IterationCaseCapture> {
  const capture: IterationCaseCapture = { image: null, viewport: page.viewportSize(), text: "" };
  async function captureStep(stage: string, operation: (attempt: number) => Promise<void>): Promise<void> {
    for (let attempt = 0; attempt < 2; attempt++) {
      try {
        await operation(attempt);
        return;
      } catch (error) {
        inspectionDiagnostic(diagnostics, {
          code: "INSPECTION_STATE_CAPTURE_" + (attempt === 0 ? "RETRY" : "FAILED"),
          url: page.url(),
          message: stage + ": " + String(error),
        });
      }
    }
    errors.push("INSPECTION_STATE_CAPTURE_FAILED");
  }
  await captureStep("Bereitschaft", async () => {
    if (!changedSelectors) await waitInspectionMedia(page);
    await waitInspectionNavigation(page);
    if (changedSelectors) await waitChangedContent(page);
    else {
      await waitPresentationReady(page, "viewport");
      await waitVisibleEmbeddedFrames(page);
    }
  });
  await captureStep("Text", async () => {
    const text = changedSelectors
      ? (await Promise.all(changedSelectors.map((selector) => page.locator("css=" + selector).allTextContents()))).flat().join("\n")
      : await page.locator("body").innerText();
    capture.text = text.slice(0, 128_000);
    if (text.length > 128_000) throw new Error("INSPECTION_TEXT_LIMIT");
  });
  await captureStep("Screenshot", async (attempt) => {
    const image = await page.screenshot({ type: "jpeg", quality: attempt === 0 ? 80 : 60, animations: "disabled", timeout: 15_000 });
    capture.image = await artifacts.write(width, image);
  });
  if (!changedSelectors) await recordInspectionLayout(page, errors);
  return capture;
}
