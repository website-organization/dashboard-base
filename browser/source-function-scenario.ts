import type { Browser, BrowserContext } from "playwright";
import { blockedFunctionCase } from "./function-contract-cases.js";
import { executeFunctionCase } from "./function-cases.js";
import { executeFunctionCatalog } from "./catalog-execute.js";
import { collectionRunner } from "./collection-execute.js";
import { CollectionSession } from "./collection-session.js";
import { FunctionDownloadArtifacts } from "./download-artifacts.js";
import { executeFunctionDownload } from "./download-execute.js";
import { executeFunctionForm } from "./form-execute.js";
import { FunctionFormSession } from "./form-session.js";
import type { SourceFunctionView } from "./function-proof.js";
import { functionContext, inspectFunctionPage } from "./function-context.js";
import { inspectOriginalPresentation } from "./presentation-capture.js";
import { recordInformationFailure } from "./presentation-failure.js";
import type { FunctionPlanPayload } from "./function-plan.js";
import type { SourceFunctionTask } from "./function-task.js";
import { PanoramaArtifacts } from "./panorama-artifacts.js";
import { PanoramaExecutionFailure } from "./panorama-failure.js";
import { executePanorama } from "./panorama-execute.js";

export async function sourceFunctionScenario(
  browser: Browser,
  task: SourceFunctionTask,
  payload: FunctionPlanPayload,
  directory?: string,
  views: SourceFunctionView[] = [],
): Promise<SourceFunctionView[]> {
  const artifacts = directory ? new PanoramaArtifacts(directory, task.id) : undefined;
  const downloadArtifacts = directory ? new FunctionDownloadArtifacts(directory, task.id) : undefined;
  for (const width of [1440, 390]) {
    if (payload.reused_widths?.includes(width)) continue;
    if (Date.parse(task.expires_at) <= Date.now()) throw new Error("FUNCTION_TASK_EXPIRED");
    const errors: string[] = [];
    const images = new Map<string, string>();
    const formSession = payload.forms?.length ? new FunctionFormSession(payload.forms) : undefined;
    const collections = new CollectionSession(payload.collections ?? [], task.origin);
    const features = { downloads: payload.downloads, forms: formSession, maps: payload.maps, collections };
    let context: BrowserContext | undefined;
    const view: SourceFunctionView = {
      width,
      cases: [],
      checks: { navigation: "FAILED", layout: "FAILED", resources: "FAILED", information: "FAILED" },
    };
    views.push(view);
    try {
      context = await functionContext(browser, task, width, errors, images, features);
      const page = await context.newPage();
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
      } catch (error) {
        recordInformationFailure(view, error);
        if (view.checks.navigation !== "PASSED") errors.push("FUNCTION_PAGE_PRESENTATION_FAILED");
      }
      try {
        await inspectOriginalPresentation(page, task, payload, view, images, directory);
        view.checks.information = view.information_error ? "FAILED" : "PASSED";
      } catch (error) {
        recordInformationFailure(view, error);
      }
      for (const scenario of payload.cases) {
        if (blockedFunctionCase(view, payload, scenario)) continue;
        const reusedCase = payload.reused_cases?.[String(width)]?.find((entry) => entry.id === scenario.id);
        if (reusedCase) {
          view.cases.push({ ...reusedCase });
          continue;
        }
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
              try {
                view.panoramas.push(await executePanorama(page, target, tour, width, artifacts, images));
              } catch (error) {
                if (error instanceof PanoramaExecutionFailure) {
                  view.panoramas.push(error.proof);
                  view.information_failures = [...(view.information_failures ?? []), ...error.failures];
                }
                throw error;
              }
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
        try {
          const inspected = await inspectFunctionPage(page);
          if (inspected.layout !== "PASSED") view.checks.layout = "FAILED";
          if (inspected.resources !== "PASSED") view.checks.resources = "FAILED";
        } catch (error) {
          recordInformationFailure(view, error);
          view.checks.resources = "FAILED";
        }
      }
      if (errors.length) view.checks.resources = "FAILED";
      if (view.collection_failures?.length === 0) delete view.collection_failures;
    } catch (error) {
      recordInformationFailure(view, error);
      view.checks.resources = "FAILED";
    } finally {
      try {
        await context?.close();
      } catch (error) {
        recordInformationFailure(view, error);
        view.checks.resources = "FAILED";
      }
    }
  }
  return views;
}
