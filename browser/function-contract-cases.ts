import type { FunctionCase } from "./function-cases.js";
import type { SourceFunctionView } from "./function-proof.js";
import type { FunctionPlanPayload } from "./function-plan.js";

export function executableFunctionCases(cases: FunctionCase[], value: unknown): { blocked: string[]; executable: FunctionCase[] } {
  if (!Array.isArray(value) || !value.every((id): id is string => typeof id === "string" && cases.some((entry) => entry.id === id)))
    throw new Error("FUNCTION_PLAN_BLOCKED_CASES");
  if (new Set(value).size !== value.length) throw new Error("FUNCTION_PLAN_BLOCKED_CASES");
  return { blocked: value, executable: cases.filter((scenario) => !value.includes(scenario.id)) };
}

export function blockedFunctionCase(view: SourceFunctionView, payload: FunctionPlanPayload, scenario: FunctionCase): boolean {
  if (!payload.blocked_cases?.includes(scenario.id)) return false;
  view.cases.push({ id: scenario.id, status: "FAILED", completed_steps: 0, failed_step: 0, error: "FUNCTION_CONTRACT_UNAVAILABLE", duration_ms: 0 });
  return true;
}
