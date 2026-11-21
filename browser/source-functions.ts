import { chromium, type Browser } from "playwright";
import { browserLaunchOptions } from "./launch.js";
import { executeFunctionCase } from "./function-cases.js";
import { executeFunctionCatalog } from "./catalog-execute.js";
import { collectionRunner } from "./collection-execute.js";
import { CollectionSession } from "./collection-session.js";
import { FunctionDownloadArtifacts } from "./download-artifacts.js";
import { executeFunctionDownload } from "./download-execute.js";
import { executeFunctionForm } from "./form-execute.js";
import { FunctionFormSession } from "./form-session.js";
import type { SourceFunctionProof, SourceFunctionView } from "./function-proof.js";
export type { SourceFunctionProof, SourceFunctionView } from "./function-proof.js";
import { functionContext, inspectFunctionPage } from "./function-context.js";
import { inspectOriginalPresentation } from "./presentation-capture.js";
import { recordInformationFailure } from "./presentation-failure.js";
import type { FunctionPlanPayload } from "./function-plan.js";
import type { SourceFunctionTask } from "./function-task.js";
import { functionExecutionMilliseconds } from "./function-task.js";
import { PanoramaArtifacts } from "./panorama-artifacts.js";
import { executePanorama } from "./panorama-execute.js";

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
    const formSession = payload.forms?.length ? new FunctionFormSession(payload.forms) : undefined;
    const collections = new CollectionSession(payload.collections ?? [], task.origin);
    const features = { downloads: payload.downloads, forms: formSession, maps: payload.maps, collections };
    const context = await functionContext(browser, task, width, errors, images, features);
    try {
      const page = await context.newPage();
      const view: SourceFunctionView = {
        width,
        cases: [],
        checks: { navigation: "FAILED", layout: "FAILED", resources: "FAILED", information: "FAILED" },
      };
      if (payload.tours?.length) view.panoramas = [];
      if (payload.downloads?.length) view.downloads = [];
      if (payload.forms?.length) view.forms = [];
      if (payload.catalogs?.length) view.catalogs = [];
      if (payload.collections?.length) view.collections = [];
      if (payload.collections?.length) view.collection_failures = [];
      try {
        const destination = new URL(payload.path, task.origin + "/").href;
        const response = await page.goto(destination);
        if (response?.status() !== 200 || page.url() !== destination) throw new Error("FUNCTION_PAGE_UNAVAILABLE");
        view.checks = { ...view.checks, navigation: "PASSED", ...(await inspectFunctionPage(page)) };
        await inspectOriginalPresentation(page, task, payload, view, images, directory);
        view.checks.information = "PASSED";
      } catch (error) {
        recordInformationFailure(view, error);
        if (view.checks.navigation !== "PASSED") errors.push("FUNCTION_PAGE_PRESENTATION_FAILED");
      }
      for (const scenario of payload.cases) {
        collections.reset();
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
            async (target, identifier) => {
              const contract = payload.forms?.find((entry) => entry.id === identifier && entry.case_id === scenario.id);
              if (!contract || !formSession || !view.forms) throw new Error("FUNCTION_FORM_SCOPE_MISSING");
              view.forms.push(await executeFunctionForm(page, target, contract, formSession, task.origin));
            },
            payload.maps,
            async (target, identifier) => {
              const contract = payload.catalogs?.find((entry) => entry.id === identifier && entry.case_id === scenario.id);
              if (!contract || !view.catalogs) throw new Error("FUNCTION_CATALOG_SCOPE_MISSING");
              view.catalogs.push(await executeFunctionCatalog(page, target, contract, images));
            },
            collectionRunner(page, scenario.id, payload.collections, view, images, collections),
          ),
        );
        const inspected = await inspectFunctionPage(page);
        if (inspected.layout !== "PASSED") view.checks.layout = "FAILED";
        if (inspected.resources !== "PASSED") view.checks.resources = "FAILED";
      }
      if (errors.length) view.checks.resources = "FAILED";
      if (view.collection_failures?.length === 0) delete view.collection_failures;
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
    browser = await chromium.launch(browserLaunchOptions());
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
