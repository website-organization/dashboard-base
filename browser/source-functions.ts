import { chromium, type Browser } from "playwright";
import type { FunctionResult } from "./function-cases.js";
import { executeFunctionCase } from "./function-cases.js";
import { FunctionDownloadArtifacts } from "./download-artifacts.js";
import { executeFunctionDownload } from "./download-execute.js";
import type { FunctionDownloadProof } from "./download-types.js";
import { functionContext, inspectFunctionPage } from "./function-context.js";
import { checkOriginalInformation } from "./function-information.js";
import type { FunctionPlanPayload } from "./function-plan.js";
import type { SourceFunctionTask } from "./function-task.js";
import { functionExecutionMilliseconds } from "./function-task.js";
import { PanoramaArtifacts } from "./panorama-artifacts.js";
import { executePanorama } from "./panorama-execute.js";
import type { PanoramaProof } from "./panorama-types.js";

export interface SourceFunctionView {
  width: number;
  cases: FunctionResult[];
  checks: Record<"navigation" | "layout" | "resources" | "information", "PASSED" | "FAILED">;
  panoramas?: PanoramaProof[];
  downloads?: FunctionDownloadProof[];
}

export interface SourceFunctionProof {
  id: string;
  build_id: number;
  page_index: number;
  source_sha256: string;
  plan_sha256: string;
  checked_at: string;
  views: SourceFunctionView[];
  status: "PASSED" | "FAILED";
  error: string | null;
}

export async function sourceFunctionScenario(
  browser: Browser,
  task: SourceFunctionTask,
  payload: FunctionPlanPayload,
  directory?: string,
): Promise<SourceFunctionView[]> {
  const views: SourceFunctionView[] = [];
  const artifacts = directory ? new PanoramaArtifacts(directory, task.id) : undefined;
  const downloadArtifacts = directory ? new FunctionDownloadArtifacts(directory, task.id) : undefined;
  for (const width of [1440, 390]) {
    if (Date.parse(task.expires_at) <= Date.now()) throw new Error("FUNCTION_TASK_EXPIRED");
    const errors: string[] = [];
    const images = new Map<string, string>();
    const context = await functionContext(browser, task, width, errors, images, payload.downloads);
    try {
      const page = await context.newPage();
      const view: SourceFunctionView = {
        width,
        cases: [],
        checks: { navigation: "FAILED", layout: "FAILED", resources: "FAILED", information: "FAILED" },
      };
      if (payload.tours?.length) view.panoramas = [];
      if (payload.downloads?.length) view.downloads = [];
      try {
        const destination = new URL(payload.path, task.origin + "/").href;
        const response = await page.goto(destination);
        if (response?.status() !== 200 || page.url() !== destination) throw new Error("FUNCTION_PAGE_UNAVAILABLE");
        view.checks = { ...view.checks, navigation: "PASSED", ...(await inspectFunctionPage(page)) };
        await checkOriginalInformation(page, task.origin, payload.information, images);
        view.checks.information = "PASSED";
      } catch {
        if (view.checks.navigation !== "PASSED") errors.push("FUNCTION_PAGE_PRESENTATION_FAILED");
      }
      for (const scenario of payload.cases) {
        if (Date.parse(task.expires_at) <= Date.now()) throw new Error("FUNCTION_TASK_EXPIRED");
        view.cases.push(
          await executeFunctionCase(
            page,
            scenario,
            task.origin,
            async (target, identifier) => {
              const tour = payload.tours?.find((entry) => entry.id === identifier && entry.case_id === scenario.id);
              if (!tour || !artifacts || !view.panoramas) throw new Error("FUNCTION_PANORAMA_SCOPE_MISSING");
              view.panoramas.push(await executePanorama(page, target, tour, width, artifacts, images));
            },
            async (target, identifier) => {
              const contract = payload.downloads?.find((entry) => entry.id === identifier && entry.case_id === scenario.id);
              if (!contract || !downloadArtifacts || !view.downloads) throw new Error("FUNCTION_DOWNLOAD_SCOPE_MISSING");
              view.downloads.push(await executeFunctionDownload(page, target, contract, width, downloadArtifacts));
            },
          ),
        );
        const inspected = await inspectFunctionPage(page);
        if (inspected.layout !== "PASSED") view.checks.layout = "FAILED";
        if (inspected.resources !== "PASSED") view.checks.resources = "FAILED";
      }
      if (errors.length) view.checks.resources = "FAILED";
      views.push(view);
    } finally {
      await context.close();
    }
  }
  return views;
}

export async function executeSourceFunctions(
  task: SourceFunctionTask,
  payload: FunctionPlanPayload,
  directory: string,
): Promise<SourceFunctionProof> {
  const proof: SourceFunctionProof = {
    id: task.id,
    build_id: task.build_id,
    page_index: task.page_index,
    source_sha256: payload.source_sha256,
    plan_sha256: payload.plan_sha256,
    checked_at: new Date().toISOString(),
    views: [],
    status: "FAILED",
    error: null,
  };
  let browser: Browser | undefined;
  let timeout: ReturnType<typeof setTimeout> | undefined;
  try {
    const milliseconds = functionExecutionMilliseconds(task, payload);
    browser = await chromium.launch({ headless: true, chromiumSandbox: true });
    proof.views = await Promise.race([
      sourceFunctionScenario(browser, task, payload, directory),
      new Promise<never>((_, reject) => {
        timeout = setTimeout(() => reject(new Error("FUNCTION_TASK_TIMEOUT")), milliseconds);
      }),
    ]);
    const passed = proof.views.every(
      (view) => Object.values(view.checks).every((status) => status === "PASSED") && view.cases.every((scenario) => scenario.status === "PASSED"),
    );
    proof.status = passed ? "PASSED" : "FAILED";
    proof.error = passed ? null : "FUNCTION_VERIFICATION_FAILED";
  } catch (error) {
    const message = error instanceof Error ? error.message : "FUNCTION_EXECUTION_FAILED";
    proof.error = /^FUNCTION_[A-Z_]{1,60}$/.test(message) ? message : "FUNCTION_EXECUTION_FAILED";
  } finally {
    clearTimeout(timeout);
    await browser?.close();
    proof.checked_at = new Date().toISOString();
  }
  return proof;
}
