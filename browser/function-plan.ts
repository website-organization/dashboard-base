import { reusedFunctionCases } from "./function-reuse.js";
import type { FunctionResult } from "./function-types.js";
import { executableFunctionCases } from "./function-contract-cases.js";
import type { FunctionCase } from "./function-cases.js";
import { functionCase } from "./function-case-protocol.js";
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
import { digest, functionPath, record } from "./function-values.js";
import { panoramaContract } from "./panorama-protocol.js";
import type { PanoramaContract } from "./panorama-types.js";
import { functionMaps, mapFrameUrl, type FunctionMapContract } from "./map-frames.js";
import { presentationRequest, type PresentationRequest } from "./presentation-request.js";

export interface FunctionPlanPayload {
  source_sha256: string;
  plan_sha256: string;
  path: string;
  cases: FunctionCase[];
  blocked_cases?: string[];
  reused_widths?: number[];
  reused_cases?: Record<string, FunctionResult[]>;
  information: FunctionInformation;
  tours?: PanoramaContract[];
  downloads?: FunctionDownloadContract[];
  forms?: FunctionFormContract[];
  maps?: FunctionMapContract[];
  catalogs?: FunctionCatalogContract[];
  collections?: FunctionCollectionContract[];
  presentation?: PresentationRequest;
}

export { functionCase, functionStep } from "./function-case-protocol.js";

export function functionPlanPayload(value: unknown): FunctionPlanPayload {
  const payload = record(value);
  const fields = ["cases", "information", "path", "plan_sha256", "source_sha256"];
  if ("blocked_cases" in payload) fields.push("blocked_cases");
  if ("reused_widths" in payload) fields.push("reused_widths");
  if ("reused_cases" in payload) fields.push("reused_cases");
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
  const reused = payload.reused_widths ?? [];
  if (!Array.isArray(reused) || reused.some((width: unknown) => width !== 1440 && width !== 390) || new Set(reused).size !== reused.length)
    throw new Error("FUNCTION_REUSED_WIDTHS_INVALID");
  const presentationScope = "presentation" in payload ? presentationRequest(payload.presentation, payload.path) : undefined;
  const allowed = [payload.path, ...(presentationScope?.paths ?? [])];
  const cases = payload.cases.map((scenario: unknown) => {
    const path = record(scenario).path;
    if (!functionPath(path) || !allowed.includes(path)) throw new Error("FUNCTION_PLAN_CASE_SCOPE");
    return functionCase(scenario, path);
  });
  const { blocked, executable } = executableFunctionCases(cases, payload.blocked_cases ?? []);
  const hasDownloads = executable.some((scenario) => scenario.steps.some((step) => step.kind === "download"));
  const downloads = hasDownloads || "downloads" in payload ? functionDownloads(payload.downloads, executable) : undefined;
  const hasForms = executable.some((scenario) => scenario.steps.some((step) => step.kind === "form"));
  const forms = hasForms || "forms" in payload ? functionForms(payload.forms, executable) : undefined;
  const hasCatalogs = executable.some((scenario) => scenario.steps.some((step) => step.kind === "catalog"));
  const catalogs = hasCatalogs || "catalogs" in payload ? functionCatalogs(payload.catalogs, executable) : undefined;
  const hasCollections = executable.some((scenario) => scenario.steps.some((step) => step.kind === "locations"));
  const collections = hasCollections || "collections" in payload ? functionCollections(payload.collections, executable) : undefined;
  const mapSteps = executable.flatMap((scenario) =>
    scenario.steps.filter((step) => step.kind === "frame" && mapFrameUrl(step.value)).map((step) => ({ url: step.value, caseId: scenario.id })),
  );
  const maps = mapSteps.length || "maps" in payload ? functionMaps(payload.maps, mapSteps) : undefined;
  if (new Set(cases.map((scenario) => scenario.id)).size !== cases.length) throw new Error("FUNCTION_PLAN_CASE_DUPLICATE");
  const required = executable.flatMap((scenario) =>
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
    ...(reused.length ? { reused_widths: reused as number[] } : {}),
    ...("reused_cases" in payload ? { reused_cases: reusedFunctionCases(payload.reused_cases, cases) } : {}),
    ...(blocked.length ? { blocked_cases: blocked } : {}),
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
