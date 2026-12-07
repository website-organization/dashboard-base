import type { FunctionCase, FunctionStep } from "./function-types.js";
import { functionInteractions } from "./function-types.js";
import { validateNumericInteraction } from "./function-gestures.js";
import { functionPath, record, string } from "./function-values.js";
import { mapFrameUrl } from "./map-frames.js";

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
  if (step.kind === "download" && !/^(?:p[0-9]{1,3}:control[0-9]{1,5}|change:[a-z0-9][a-z0-9_-]{0,63})$/.test(step.value))
    throw new Error("FUNCTION_DOWNLOAD_STEP_ID");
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
