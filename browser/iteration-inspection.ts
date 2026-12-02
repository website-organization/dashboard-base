import { chromium, type Browser } from "playwright";
import { browserLaunchOptions } from "./launch.js";
import { iterationContext } from "./iteration-context.js";
import type { IterationPayload, IterationTask } from "./iteration-protocol.js";
import type { FunctionResult } from "./function-types.js";
import type { PresentationPage } from "./presentation-types.js";
import { capturePresentation } from "./presentation-capture.js";
import { IterationArtifacts } from "./iteration-artifacts.js";
import { captureIterationCase, type IterationCaseCapture } from "./iteration-case-capture.js";
import { executeFunctionCase } from "./function-cases.js";
import { inspectFunctionPage } from "./function-context.js";
import { IterationDownloads } from "./iteration-downloads.js";
import type { FunctionDownloadProof } from "./download-types.js";
import { IterationForms } from "./iteration-forms.js";
import type { FunctionFormProof } from "./form-types.js";

interface IterationCase extends IterationCaseCapture {
  result: FunctionResult;
}
interface IterationView {
  width: number;
  presentation: PresentationPage | null;
  cases: IterationCase[];
  errors: string[];
  downloads: FunctionDownloadProof[];
  forms: FunctionFormProof[];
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
    const downloads = new IterationDownloads(payload.downloads ?? [], directory, task.id, width);
    const forms = new IterationForms(payload.forms ?? []);
    const view: IterationView = { width, presentation: null, cases: [], errors: [], downloads: downloads.proofs, forms: forms.proofs };
    proof.views.push(view);
    const context = await iterationContext(browser, task, width, view.errors, downloads.paths(), forms.session);
    try {
      const page = await context.newPage();
      view.presentation = await capturePresentation(page, payload.path, task, width, artifacts);
      const checks = await inspectFunctionPage(page);
      if (Object.values(checks).some((status) => status !== "PASSED")) view.errors.push("INSPECTION_PAGE_CHECKS_FAILED");
      for (const scenario of payload.cases) {
        if (!scenario.widths.includes(width)) continue;
        if (Date.parse(task.expires_at) <= Date.now()) throw new Error("INSPECTION_TASK_EXPIRED");
        let capture: IterationCaseCapture = { image: null, viewport: null, text: "" };
        const download = (target: Parameters<typeof downloads.perform>[1], identifier: string) =>
          downloads.perform(page, target, identifier, scenario.id);
        const form = (target: Parameters<typeof forms.perform>[1], identifier: string) =>
          forms.perform(page, target, identifier, scenario.id, task.origin);
        const result = await executeFunctionCase(page, scenario, task.origin, undefined, download, form, [], undefined, undefined, async () => {
          capture = await captureIterationCase(page, width, artifacts, view.errors);
        });
        view.cases.push({ ...capture, result });
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : "INSPECTION_VIEW_FAILED";
      view.errors.push(/^(?:FUNCTION|INSPECTION)_[A-Z_]{1,60}$/.test(message) ? message : "INSPECTION_VIEW_FAILED");
    } finally {
      await context.close();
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
    browser = await chromium.launch(browserLaunchOptions());
    const duration = Math.min(750_000, Date.parse(task.expires_at) - Date.now() - 30_000);
    if (duration <= 0) throw new Error("INSPECTION_TASK_EXPIRED");
    await Promise.race([
      inspectViews(browser, task, payload, directory, proof),
      new Promise<never>((_, reject) => {
        timeout = setTimeout(() => reject(new Error("INSPECTION_TASK_TIMEOUT")), duration);
      }),
    ]);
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
  } catch (error) {
    const message = error instanceof Error ? error.message : "INSPECTION_EXECUTION_FAILED";
    proof.error = /^INSPECTION_[A-Z_]{1,60}$/.test(message) ? message : "INSPECTION_EXECUTION_FAILED";
  } finally {
    clearTimeout(timeout);
    await browser?.close();
    proof.checked_at = new Date().toISOString();
  }
  return proof;
}
