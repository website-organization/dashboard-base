import type { FunctionCase, FunctionStep } from "./function-cases.js";
import { functionInteractions } from "./function-types.js";
import type { FunctionInformation } from "./function-information.js";
import { functionInformation } from "./information-protocol.js";
import { functionCatalogs } from "./catalog-protocol.js";
import type { FunctionCatalogContract } from "./catalog-types.js";
import { functionCollections } from "./collection-protocol.js";
import type { FunctionCollectionContract } from "./collection-types.js";
import { functionDownloads } from "./download-protocol.js";
import type { FunctionDownloadContract } from "./download-types.js";
import type { FunctionFormContract } from "./form-types.js";
import { functionForms } from "./form-protocol.js";
import { validateNumericInteraction } from "./function-gestures.js";
import { digest, functionPath, record, string } from "./function-values.js";
import { panoramaContract } from "./panorama-protocol.js";
import type { PanoramaContract } from "./panorama-types.js";
import { functionMaps, mapFrameUrl, type FunctionMapContract } from "./map-frames.js";
import { presentationRequest, type PresentationRequest } from "./presentation-request.js";

export interface FunctionPlanPayload {
  source_sha256: string;
  plan_sha256: string;
  path: string;
  cases: FunctionCase[];
  information: FunctionInformation;
  tours?: PanoramaContract[];
  downloads?: FunctionDownloadContract[];
  forms?: FunctionFormContract[];
  maps?: FunctionMapContract[];
  catalogs?: FunctionCatalogContract[];
  collections?: FunctionCollectionContract[];
  presentation?: PresentationRequest;
}

export function functionStep(value: unknown): FunctionStep {
  const step = record(value);
  if (Object.keys(step).sort().join() !== "attribute,kind,selector,value") throw new Error("FUNCTION_PLAN_STEP_FIELDS");
  const actions = [...functionInteractions];
  const assertions = ["text", "value", "count", "visible", "hidden", "attribute", "url", "range", "size", "frame"];
  if (typeof step.kind !== "string" || ![...actions, ...assertions].includes(step.kind)) throw new Error("FUNCTION_PLAN_STEP_KIND");
  if (
    !string(step.selector, 500, step.kind === "url" || step.kind === "resize") ||
    !string(step.value, 8000, true) ||
    !string(step.attribute, 100, true)
  )
    throw new Error("FUNCTION_PLAN_STEP_LIMIT");
  if (step.selector.includes(">>") || ((step.kind === "url" || step.kind === "resize") && step.selector)) throw new Error("FUNCTION_PLAN_SELECTOR");
  if (!["attribute", "range"].includes(step.kind) && step.attribute) throw new Error("FUNCTION_PLAN_ATTRIBUTE");
  if (["attribute", "range"].includes(step.kind) && !/^[a-zA-Z_:][a-zA-Z0-9_.:-]*$/.test(step.attribute)) throw new Error("FUNCTION_PLAN_ATTRIBUTE");
  if (step.kind === "count" && !/^(?:0|[1-9][0-9]{0,4})$/.test(step.value)) throw new Error("FUNCTION_PLAN_COUNT");
  if (["text", "value", "url", "press"].includes(step.kind) && !step.value) throw new Error("FUNCTION_PLAN_EXPECTATION");
  if (step.kind === "press" && !["Enter", "Space", "Tab", "Escape", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(step.value))
    throw new Error("FUNCTION_PLAN_KEY");
  validateNumericInteraction(step.kind, step.value);
  if (step.kind === "tour" && !/^p[0-9]{1,3}:panorama[0-9]{1,3}$/.test(step.value)) throw new Error("FUNCTION_PANORAMA_STEP_ID");
  if (step.kind === "frame" && !functionPath(step.value) && !mapFrameUrl(step.value)) throw new Error("FUNCTION_FRAME_EXPECTATION");
  if (step.kind === "download" && !/^p[0-9]{1,3}:control[0-9]{1,5}$/.test(step.value)) throw new Error("FUNCTION_DOWNLOAD_STEP_ID");
  if (step.kind === "form" && !/^p[0-9]{1,3}:form[0-9]{1,3}$/.test(step.value)) throw new Error("FUNCTION_FORM_STEP_ID");
  if (step.kind === "catalog" && !/^p[0-9]{1,3}:catalog0$/.test(step.value)) throw new Error("FUNCTION_CATALOG_STEP_ID");
  if (step.kind === "locations" && !/^p[0-9]{1,3}:control[0-9]{1,3}$/.test(step.value)) throw new Error("FUNCTION_COLLECTION_STEP_ID");
  return step as unknown as FunctionStep;
}

export function functionCase(value: unknown, path: string): FunctionCase {
  const scenario = record(value);
  if (Object.keys(scenario).sort().join() !== "description,id,path,steps") throw new Error("FUNCTION_PLAN_CASE_FIELDS");
  if (!string(scenario.id, 64) || !/^[a-z0-9][a-z0-9_-]{0,63}$/.test(scenario.id)) throw new Error("FUNCTION_PLAN_CASE_ID");
  if (scenario.path !== path || !string(scenario.description, 1000)) throw new Error("FUNCTION_PLAN_CASE_SCOPE");
  if (!Array.isArray(scenario.steps) || scenario.steps.length < 3 || scenario.steps.length > 48) throw new Error("FUNCTION_PLAN_CASE_STEPS");
  const steps = scenario.steps.map(functionStep);
  if (steps.some((step) => step.kind === "tour") && steps.some((step) => step.kind === "resize")) throw new Error("FUNCTION_PANORAMA_RESIZE_CASE");
  const actions = new Set<string>(functionInteractions);
  let before = false;
  let changed = false;
  let after = false;
  for (const step of steps) {
    if (actions.has(step.kind)) changed ||= before;
    else if (changed) after = true;
    else before = true;
  }
  if (!before || !changed || !after) throw new Error("FUNCTION_PLAN_CASE_TRANSITION");
  return { id: scenario.id, path, description: scenario.description, steps };
}

export function functionPlanPayload(value: unknown): FunctionPlanPayload {
  const payload = record(value);
  const fields = ["cases", "information", "path", "plan_sha256", "source_sha256"];
  if ("tours" in payload) fields.push("tours");
  if ("downloads" in payload) fields.push("downloads");
  if ("forms" in payload) fields.push("forms");
  if ("maps" in payload) fields.push("maps");
  if ("catalogs" in payload) fields.push("catalogs");
  if ("collections" in payload) fields.push("collections");
  if ("presentation" in payload) fields.push("presentation");
  if (Object.keys(payload).sort().join() !== fields.sort().join()) throw new Error("FUNCTION_PLAN_FIELDS");
  if (!digest(payload.source_sha256) || !digest(payload.plan_sha256) || !functionPath(payload.path)) throw new Error("FUNCTION_PLAN_IDENTITY");
  if (!Array.isArray(payload.cases) || payload.cases.length > 128) throw new Error("FUNCTION_PLAN_CASE_LIMIT");
  const cases = payload.cases.map((scenario) => functionCase(scenario, String(payload.path)));
  const hasDownloads = cases.some((scenario) => scenario.steps.some((step) => step.kind === "download"));
  const downloads = hasDownloads || "downloads" in payload ? functionDownloads(payload.downloads, cases) : undefined;
  const hasForms = cases.some((scenario) => scenario.steps.some((step) => step.kind === "form"));
  const forms = hasForms || "forms" in payload ? functionForms(payload.forms, cases) : undefined;
  const hasCatalogs = cases.some((scenario) => scenario.steps.some((step) => step.kind === "catalog"));
  const catalogs = hasCatalogs || "catalogs" in payload ? functionCatalogs(payload.catalogs, cases) : undefined;
  const hasCollections = cases.some((scenario) => scenario.steps.some((step) => step.kind === "locations"));
  const collections = hasCollections || "collections" in payload ? functionCollections(payload.collections, cases) : undefined;
  const mapSteps = cases.flatMap((scenario) =>
    scenario.steps.filter((step) => step.kind === "frame" && mapFrameUrl(step.value)).map((step) => ({ url: step.value, caseId: scenario.id })),
  );
  const maps = mapSteps.length || "maps" in payload ? functionMaps(payload.maps, mapSteps) : undefined;
  if (new Set(cases.map((scenario) => scenario.id)).size !== cases.length) throw new Error("FUNCTION_PLAN_CASE_DUPLICATE");
  const required = cases.flatMap((scenario) =>
    scenario.steps.filter((step) => step.kind === "tour").map((step) => ({ id: step.value, caseId: scenario.id })),
  );
  let tours: PanoramaContract[] | undefined;
  if (required.length || "tours" in payload) {
    if (!Array.isArray(payload.tours) || payload.tours.length < 1 || payload.tours.length > 4 || payload.tours.length !== required.length)
      throw new Error("FUNCTION_PANORAMA_PLAN_SCOPE");
    tours = payload.tours.map(panoramaContract);
    if (
      new Set(tours.map((tour) => tour.id)).size !== tours.length ||
      tours.some((tour) => !required.some((entry) => entry.id === tour.id && entry.caseId === tour.case_id))
    )
      throw new Error("FUNCTION_PANORAMA_PLAN_BINDING");
  }
  return {
    source_sha256: payload.source_sha256,
    plan_sha256: payload.plan_sha256,
    path: payload.path,
    cases,
    information: functionInformation(payload.information, payload.path),
    ...(tours ? { tours } : {}),
    ...(downloads ? { downloads } : {}),
    ...(forms ? { forms } : {}),
    ...(maps ? { maps } : {}),
    ...(catalogs ? { catalogs } : {}),
    ...(collections ? { collections } : {}),
    ...("presentation" in payload ? { presentation: presentationRequest(payload.presentation, String(payload.path)) } : {}),
  };
}
