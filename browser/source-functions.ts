import { chromium, type Browser } from "playwright";
import { browserLaunchOptions } from "./launch.js";
import type { SourceFunctionProof } from "./function-proof.js";
export type { SourceFunctionProof, SourceFunctionView } from "./function-proof.js";
export { sourceFunctionScenario } from "./source-function-scenario.js";
import { sourceFunctionScenario } from "./source-function-scenario.js";
import type { FunctionPlanPayload } from "./function-plan.js";
import type { SourceFunctionTask } from "./function-task.js";
import { functionExecutionMilliseconds } from "./function-task.js";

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
      sourceFunctionScenario(browser, task, payload, directory, proof.views),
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
