import { OriginalInformationFailure } from "./function-information.js";
import type { SourceFunctionView } from "./function-proof.js";

export interface PresentationGeometryFailure {
  path: string;
  expected_top: number;
  actual_top: number;
  expected_height: number;
  actual_height: number;
  expected_width: number;
  actual_width: number;
}

export class PresentationCaptureFailure extends Error {
  constructor(readonly geometry: PresentationGeometryFailure) {
    super("FUNCTION_PRESENTATION_CHANGED_DURING_CAPTURE");
  }
}

export class PresentationGeometryError extends Error {
  constructor(
    readonly geometry: {
      actual_width: number;
      expected_width: number;
      actual_viewport_height: number;
      expected_viewport_height: number;
      actual_page_height: number;
      minimum_page_height: number;
      maximum_page_height: number | null;
    },
  ) {
    super("FUNCTION_PRESENTATION_GEOMETRY");
  }
}

export function recordInformationFailure(view: SourceFunctionView, error: unknown): void {
  const reason = error instanceof Error ? error.message : "FUNCTION_INFORMATION_CHECK_FAILED";
  view.information_error = /^FUNCTION_[A-Z_]{1,60}$/.test(reason) ? reason : "FUNCTION_INFORMATION_CHECK_FAILED";
  view.information_failures = [...(view.information_failures ?? []), view.information_error];
  if (error instanceof OriginalInformationFailure) view.information_failures.push(...error.findings.slice(0, 512));
  if (error instanceof PresentationCaptureFailure) view.information_geometry = error.geometry;
}
