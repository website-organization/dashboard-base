import type { FunctionCase, FunctionResult } from "./function-types.js";
import { record } from "./function-values.js";

export function reusedFunctionCases(value: unknown, cases: FunctionCase[]): Record<string, FunctionResult[]> {
  const source = record(value);
  const result: Record<string, FunctionResult[]> = {};
  for (const [width, entries] of Object.entries(source)) {
    if (!["1440", "390"].includes(width) || !Array.isArray(entries)) throw new Error("FUNCTION_REUSED_CASE_SCOPE");
    const ids = new Set<string>();
    result[width] = entries.map((entry: unknown): FunctionResult => {
      const saved = record(entry);
      const scenario = cases.find((item) => item.id === saved.id);
      if (!scenario || ids.has(scenario.id)) throw new Error("FUNCTION_REUSED_CASE_SCOPE");
      if (scenario.steps.some((step) => ["tour", "download", "form", "catalog", "locations", "frame"].includes(step.kind)))
        throw new Error("FUNCTION_REUSED_CASE_SCOPE");
      if (saved.status !== "PASSED" || saved.completed_steps !== scenario.steps.length || saved.failed_step !== null || saved.error !== null)
        throw new Error("FUNCTION_REUSED_CASE_RESULT");
      if (typeof saved.duration_ms !== "number" || !Number.isInteger(saved.duration_ms) || saved.duration_ms < 0 || saved.duration_ms > 600000)
        throw new Error("FUNCTION_REUSED_CASE_RESULT");
      ids.add(scenario.id);
      return {
        id: scenario.id,
        status: "PASSED",
        completed_steps: scenario.steps.length,
        failed_step: null,
        error: null,
        duration_ms: saved.duration_ms,
      };
    });
  }
  return result;
}
