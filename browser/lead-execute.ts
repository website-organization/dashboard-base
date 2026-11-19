import assert from "node:assert/strict";
import { chromium } from "playwright";
import { browserLaunchOptions } from "./launch.js";
import type { Browser } from "playwright";
import type { LeadTask, LeadProof } from "./lead-protocol.js";
import { leadContext, leadLogin } from "./lead-session.js";
import { adminLeadFlow, freelancerFlow } from "./lead-flow.js";
import type { LeadProgress, LeadProgressReporter } from "./lead-progress.js";
import { nativeVersions, pageVersion } from "./software-versions.js";

export async function leadScenario(browser: Browser, task: LeadTask, proof: LeadProof, report?: LeadProgressReporter): Promise<void> {
  const errors: string[] = [];
  const contexts = await Promise.all([leadContext(browser, task, false), leadContext(browser, task, true)]);
  try {
    for (const context of contexts) context.on("page", (page) => page.on("pageerror", () => errors.push("LEAD_SCRIPT_ERROR")));
    const freelancer = await leadLogin(contexts[0], task, false);
    await pageVersion(freelancer, proof, "freelancer");
    await freelancerFlow(freelancer, task, proof, report);
    const admin = await leadLogin(contexts[1], task, true);
    await pageVersion(admin, proof, "admin");
    await adminLeadFlow(admin, task, proof, report);
    assert.deepEqual(errors, [], "LEAD_SCRIPT_ERRORS");
  } finally {
    await Promise.all(contexts.map((context) => context.close()));
  }
}

export async function executeLead(task: LeadTask, publish?: (progress: LeadProgress) => Promise<void>): Promise<LeadProof> {
  const proof: LeadProof = {
    id: task.id,
    jobId: task.jobId,
    status: "FAILED",
    checkedAt: new Date().toISOString(),
    checks: [],
    steps: [],
    images: [],
    error: null,
    software_versions: nativeVersions(),
  };
  let browser;
  let timeout: ReturnType<typeof setTimeout> | undefined;
  const report: LeadProgressReporter = async (active) => {
    await publish?.({
      id: task.id,
      jobId: task.jobId,
      checkedAt: new Date().toISOString(),
      checks: [...proof.checks],
      steps: [...proof.steps],
      active_step: active,
    });
  };
  try {
    browser = await chromium.launch(browserLaunchOptions());
    await Promise.race([
      leadScenario(browser, task, proof, report),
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
