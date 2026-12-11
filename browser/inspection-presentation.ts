import type { Page } from "playwright";
import { capturePresentation } from "./presentation-capture.js";
import { PresentationCaptureFailure, PresentationGeometryError } from "./presentation-failure.js";
import type { IterationTask } from "./iteration-protocol.js";
import type { IterationArtifacts } from "./iteration-artifacts.js";
import { inspectionDiagnostic, type InspectionDiagnostic } from "./inspection-diagnostics.js";
import { captureChangedPresentation } from "./inspection-changes.js";

export async function inspectionPresentation(
  page: Page,
  path: string,
  task: IterationTask,
  width: number,
  artifacts: IterationArtifacts,
  diagnostics: InspectionDiagnostic[],
  changes = false,
) {
  if (changes) return captureChangedPresentation(page, path, task, width, artifacts);
  for (let attempt = 0; ; attempt++) {
    try {
      const presentation = await capturePresentation(page, path, task, width, artifacts, undefined, true, attempt === 0);
      if (presentation.sampled && presentation.height > 24000 && presentation.layout_width === undefined)
        inspectionDiagnostic(diagnostics, {
          code: "INSPECTION_PRESENTATION_SAMPLED",
          url: page.url(),
          message: JSON.stringify({
            page_height: presentation.height,
            viewport_height: presentation.viewport_height,
            captured_tops: presentation.tiles.map((tile) => tile.top),
            scope: "Übersichtsaufnahme und gezielte Browserfälle statt vollständiger Langseitenaufnahme",
          }),
        });
      return presentation;
    } catch (error) {
      const code = error instanceof Error ? error.message : "INSPECTION_VIEW_FAILED";
      if (error instanceof PresentationGeometryError)
        inspectionDiagnostic(diagnostics, {
          code,
          url: page.url(),
          message: JSON.stringify(error.geometry),
        });
      const transient = /FUNCTION_PRESENTATION_(?:CHANGED_DURING_CAPTURE|UNSTABLE_LAYOUT|NOT_READY)/.test(code);
      if (!transient) throw error;
      inspectionDiagnostic(diagnostics, {
        code: attempt < 2 ? "INSPECTION_CAPTURE_RETRY" : "INSPECTION_CAPTURE_UNAVAILABLE",
        url: page.url(),
        message: JSON.stringify({
          attempt: attempt + 1,
          reason: code,
          geometry: error instanceof PresentationCaptureFailure ? error.geometry : null,
        }),
      });
      if (attempt >= 2 || Date.parse(task.expires_at) - Date.now() < 30_000) throw error;
    }
  }
}
