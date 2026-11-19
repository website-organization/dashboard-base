import type { FunctionCase, FunctionStep } from "./function-cases.js";
import { functionInteractions } from "./function-types.js";
import type { FunctionInformation } from "./function-information.js";
import type { FunctionMedia } from "./function-media.js";
import { functionDownloads } from "./download-protocol.js";
import type { FunctionDownloadContract } from "./download-types.js";
import type { FunctionFormContract } from "./form-types.js";
import { functionForms } from "./form-protocol.js";
import { validateNumericInteraction } from "./function-gestures.js";
import { digest, functionPath, record, string } from "./function-values.js";
import { panoramaContract } from "./panorama-protocol.js";
import type { PanoramaContract } from "./panorama-types.js";
import { functionMaps, mapFrameUrl, type FunctionMapContract } from "./map-frames.js";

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
}

export function functionInformation(value: unknown, path: string): FunctionInformation {
  const information = record(value);
  if (Object.keys(information).sort().join() !== "media,paths,texts") throw new Error("FUNCTION_INFORMATION_FIELDS");
  const { paths, texts } = information;
  if (!Array.isArray(paths) || paths.length < 1 || paths.length > 512 || !paths.every(functionPath)) throw new Error("FUNCTION_INFORMATION_PATHS");
  if (new Set(paths).size !== paths.length || !paths.includes(path)) throw new Error("FUNCTION_INFORMATION_SCOPE");
  if (!Array.isArray(texts) || texts.length > 4096 || !texts.every((text): text is string => string(text, 262144)))
    throw new Error("FUNCTION_INFORMATION_TEXTS");
  if (!Array.isArray(information.media) || information.media.length > 1024) throw new Error("FUNCTION_INFORMATION_MEDIA");
  const media = information.media.map((entry: unknown): FunctionMedia => {
    const image = record(entry);
    if (Object.keys(image).sort().join() !== "native_height,native_width,sha256" || !digest(image.sha256))
      throw new Error("FUNCTION_INFORMATION_IMAGE");
    const dimensions = [image.native_width, image.native_height];
    if (
      !dimensions.every((size) => size === null) &&
      !dimensions.every((size) => typeof size === "number" && Number.isSafeInteger(size) && size > 0 && size <= 40_000_000)
    )
      throw new Error("FUNCTION_INFORMATION_IMAGE_SIZE");
    return image as unknown as FunctionMedia;
  });
  if (new Set(media.map((image) => image.sha256)).size !== media.length) throw new Error("FUNCTION_INFORMATION_IMAGE_DUPLICATE");
  return { paths, texts, media };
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
  return step as unknown as FunctionStep;
}

export function functionCase(value: unknown, path: string): FunctionCase {
  const scenario = record(value);
  if (Object.keys(scenario).sort().join() !== "description,id,path,steps") throw new Error("FUNCTION_PLAN_CASE_FIELDS");
  if (!string(scenario.id, 64) || !/^[a-z0-9][a-z0-9_-]{0,63}$/.test(scenario.id)) throw new Error("FUNCTION_PLAN_CASE_ID");
  if (scenario.path !== path || !string(scenario.description, 1000)) throw new Error("FUNCTION_PLAN_CASE_SCOPE");
  if (!Array.isArray(scenario.steps) || scenario.steps.length < 3 || scenario.steps.length > 48) throw new Error("FUNCTION_PLAN_CASE_STEPS");
  const steps = scenario.steps.map(functionStep);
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
  if (Object.keys(payload).sort().join() !== fields.sort().join()) throw new Error("FUNCTION_PLAN_FIELDS");
  if (!digest(payload.source_sha256) || !digest(payload.plan_sha256) || !functionPath(payload.path)) throw new Error("FUNCTION_PLAN_IDENTITY");
  if (!Array.isArray(payload.cases) || payload.cases.length > 128) throw new Error("FUNCTION_PLAN_CASE_LIMIT");
  const cases = payload.cases.map((scenario) => functionCase(scenario, String(payload.path)));
  const hasDownloads = cases.some((scenario) => scenario.steps.some((step) => step.kind === "download"));
  const downloads = hasDownloads || "downloads" in payload ? functionDownloads(payload.downloads, cases) : undefined;
  const hasForms = cases.some((scenario) => scenario.steps.some((step) => step.kind === "form"));
  const forms = hasForms || "forms" in payload ? functionForms(payload.forms, cases) : undefined;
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
  };
}
