import type { LeadProof, leadChecks } from "./lead-protocol.js";
import type { LeadProgressReporter } from "./lead-progress.js";

export async function measureLeadStep(
  proof: LeadProof,
  id: (typeof leadChecks)[number],
  action: () => Promise<void>,
  report?: LeadProgressReporter,
): Promise<void> {
  await report?.(id);
  const started = performance.now();
  try {
    await action();
    proof.checks.push(id);
    proof.steps.push({ id, status: "PASSED", duration_ms: Math.round(performance.now() - started) });
  } catch (error) {
    proof.steps.push({ id, status: "FAILED", duration_ms: Math.round(performance.now() - started) });
    await report?.(null);
    throw error;
  }
  await report?.(null);
}
