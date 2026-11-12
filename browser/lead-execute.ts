import assert from "node:assert/strict";
import { chromium } from "playwright";
import type { Browser } from "playwright";
import type { LeadTask, LeadProof } from "./lead-protocol.js";
import { leadContext, leadLogin } from "./lead-session.js";
import { adminLeadFlow, freelancerFlow } from "./lead-flow.js";

export async function leadScenario(browser: Browser, task: LeadTask, proof: LeadProof): Promise<void> {
  const errors: string[] = [];
  const contexts = await Promise.all([leadContext(browser, task, false), leadContext(browser, task, true)]);
  try {
    for (const context of contexts) context.on("page", (page) => page.on("pageerror", () => errors.push("LEAD_SCRIPT_ERROR")));
    const freelancer = await leadLogin(contexts[0], task, false);
    await freelancerFlow(freelancer, task, proof);
    const admin = await leadLogin(contexts[1], task, true);
    await adminLeadFlow(admin, task, proof);
    assert.deepEqual(errors, [], "LEAD_SCRIPT_ERRORS");
  } finally {
    await Promise.all(contexts.map((context) => context.close()));
  }
}

export async function executeLead(task: LeadTask): Promise<LeadProof> {
  const proof: LeadProof = {
    id: task.id,
    jobId: task.jobId,
    status: "FAILED",
    checkedAt: new Date().toISOString(),
    checks: [],
    steps: [],
    images: [],
    error: null,
  };
  let browser;
  let timeout: ReturnType<typeof setTimeout> | undefined;
  try {
    browser = await chromium.launch({ headless: true, chromiumSandbox: true });
    await Promise.race([
      leadScenario(browser, task, proof),
      new Promise<never>((_, reject) => {
        timeout = setTimeout(() => reject(new Error("LEAD_TEST_TIMEOUT")), 180_000);
      }),
    ]);
    proof.status = "PASSED";
  } catch (error) {
    const message = error instanceof Error ? error.message : "LEAD_BROWSER_FAILED";
    proof.error = /^[A-Z_]{1,80}$/.test(message) ? message : "LEAD_BROWSER_FAILED";
  } finally {
    clearTimeout(timeout);
    await browser?.close();
    proof.checkedAt = new Date().toISOString();
  }
  return proof;
}
