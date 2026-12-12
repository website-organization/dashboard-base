import { chromium, type Browser } from "playwright";
import { localFunctionOrigin } from "./function-task.js";
import { browserLaunchOptions } from "./launch.js";
import { iterationContext } from "./iteration-context.js";
import type { IterationPayload, IterationTask } from "./iteration-protocol.js";
import type { FunctionResult } from "./function-types.js";
import type { PresentationPage } from "./presentation-types.js";
import { inspectionPresentation } from "./inspection-presentation.js";
import { inspectionDiagnostic, type InspectionDiagnostic } from "./inspection-diagnostics.js";
import { IterationArtifacts } from "./iteration-artifacts.js";
import { captureIterationCase, type IterationCaseCapture } from "./iteration-case-capture.js";
import { executeFunctionCase } from "./function-cases.js";
import { recordInspectionLayout } from "./layout.js";
import { IterationDownloads } from "./iteration-downloads.js";
import type { FunctionDownloadProof } from "./download-types.js";
import { IterationForms } from "./iteration-forms.js";
import type { FunctionFormProof } from "./form-types.js";
import { IterationGestures, type GestureEvidence } from "./iteration-gestures.js";

type IterationCase = IterationCaseCapture & { result: FunctionResult; gestures?: GestureEvidence[] };
interface IterationView {
  width: number;
  presentation: PresentationPage | null;
  cases: IterationCase[];
  errors: string[];
  downloads: FunctionDownloadProof[];
  forms: FunctionFormProof[];
  diagnostics: InspectionDiagnostic[];
}
export interface IterationProof {
  id: string;
  build_id: number;
  round: number;
  path: string;
  checked_at: string;
  status: "PASSED" | "FAILED";
  views: IterationView[];
  error: string | null;
}

async function inspectViews(browser: Browser, task: IterationTask, payload: IterationPayload, directory: string, proof: IterationProof) {
  const artifacts = new IterationArtifacts(directory, task.id);
  for (const width of [1440, 390]) {
    const changes = payload.scope === "CHANGES";
    const diagnostics: InspectionDiagnostic[] = [];
    const downloads = new IterationDownloads(payload.downloads ?? [], directory, task.id, width, diagnostics);
    const forms = new IterationForms(payload.forms ?? []);
    const view: IterationView = { width, presentation: null, cases: [], errors: [], downloads: downloads.proofs, forms: forms.proofs, diagnostics };
    proof.views.push(view);
    const { context, close } = await iterationContext(browser, task, width, view.errors, downloads.paths(), forms.session, diagnostics);
    try {
      const page = await context.newPage();
      view.presentation = await inspectionPresentation(page, payload.path, task, width, artifacts, diagnostics, changes).catch((error: unknown) => {
        inspectionDiagnostic(diagnostics, { code: "INSPECTION_OVERVIEW_FAILED", url: page.url(), message: String(error) });
        view.errors.push("INSPECTION_OVERVIEW_FAILED");
        return null;
      });
      if (view.presentation && !changes) await recordInspectionLayout(page, view.errors);
      for (const scenario of payload.cases) {
        if (!scenario.widths.includes(width)) continue;
        if (Date.parse(task.expires_at) <= Date.now()) throw new Error("INSPECTION_TASK_EXPIRED");
        let capture: IterationCaseCapture = { image: null, viewport: null, text: "" };
        const download = (target: Parameters<typeof downloads.perform>[1], identifier: string) =>
          downloads.perform(page, target, identifier, scenario.id);
        const form = (target: Parameters<typeof forms.perform>[1], identifier: string) =>
          forms.perform(page, target, identifier, scenario.id, task.origin);
        const gestures = changes ? new IterationGestures(page, width, artifacts) : undefined;
        const result = await executeFunctionCase(
          page,
          scenario,
          task.origin,
          undefined,
          download,
          form,
          [],
          undefined,
          undefined,
          async () => {
            const selectors = changes ? [...new Set(scenario.steps.map((step) => step.selector).filter(Boolean))] : undefined;
            capture = await captureIterationCase(page, width, artifacts, view.errors, selectors, diagnostics);
          },
          (diagnostic) => inspectionDiagnostic(diagnostics, diagnostic),
          gestures,
        );
        view.cases.push({ ...capture, result, ...(gestures?.evidence.length ? { gestures: gestures.evidence } : {}) });
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : "INSPECTION_VIEW_FAILED";
      view.errors.push(/^(?:FUNCTION|INSPECTION)_[A-Z_]{1,60}$/.test(message) ? message : "INSPECTION_VIEW_FAILED");
    } finally {
      await close();
    }
  }
}

export async function executeIteration(task: IterationTask, payload: IterationPayload, directory: string): Promise<IterationProof> {
  const proof: IterationProof = {
    id: task.id,
    build_id: task.build_id,
    round: task.round,
    path: payload.path,
    checked_at: new Date().toISOString(),
    status: "FAILED",
    views: [],
    error: null,
  };
  let browser: Browser | undefined;
  let timeout: ReturnType<typeof setTimeout> | undefined;
  try {
    browser = await chromium.launch(browserLaunchOptions(localFunctionOrigin(task.origin)));
    const duration = Math.min(750_000, Date.parse(task.expires_at) - Date.now() - 30_000);
    if (duration <= 0) throw new Error("INSPECTION_TASK_EXPIRED");
    await Promise.race([
      inspectViews(browser, task, payload, directory, proof),
      new Promise<never>((_, reject) => {
        timeout = setTimeout(() => reject(new Error("INSPECTION_TASK_TIMEOUT")), duration);
      }),
    ]);
  } catch (error) {
    const message = error instanceof Error ? error.message : "INSPECTION_EXECUTION_FAILED";
    proof.error = /^INSPECTION_[A-Z_]{1,60}$/.test(message) ? message : "INSPECTION_EXECUTION_FAILED";
  } finally {
    clearTimeout(timeout);
    await browser?.close();
    proof.checked_at = new Date().toISOString();
  }
  if (!proof.error) {
    const passed =
      proof.views.length === 2 &&
      proof.views.every(
        (view) =>
          view.presentation &&
          !view.errors.length &&
          view.cases.length === payload.cases.filter((scenario) => scenario.widths.includes(view.width)).length &&
          view.downloads.length ===
            (payload.downloads ?? []).filter((entry) =>
              payload.cases.some((scenario) => scenario.id === entry.case_id && scenario.widths.includes(view.width)),
            ).length &&
          view.forms.length ===
            (payload.forms ?? []).filter((entry) =>
              payload.cases.some((scenario) => scenario.id === entry.case_id && scenario.widths.includes(view.width)),
            ).length &&
          view.cases.every((entry) => entry.result.status === "PASSED" && entry.image),
      );
    proof.status = passed ? "PASSED" : "FAILED";
    proof.error = passed ? null : "INSPECTION_VERIFICATION_FAILED";
  }
  return structuredClone(proof);
}
