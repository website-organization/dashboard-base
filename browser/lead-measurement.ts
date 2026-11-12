import type { LeadProof, leadChecks } from "./lead-protocol.js";

export async function measureLeadStep(proof: LeadProof, id: (typeof leadChecks)[number], action: () => Promise<void>): Promise<void> {
  const started = performance.now();
  try {
    await action();
    proof.checks.push(id);
    proof.steps.push({ id, status: "PASSED", duration_ms: Math.round(performance.now() - started) });
  } catch (error) {
    proof.steps.push({ id, status: "FAILED", duration_ms: Math.round(performance.now() - started) });
    throw error;
  }
}
