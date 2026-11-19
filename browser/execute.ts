import assert from "node:assert/strict";
import { chromium } from "playwright";
import { browserLaunchOptions } from "./launch.js";
import type { BrowserTask, BrowserProof } from "./protocol.js";
import { inspectPreview } from "./preview.js";
import { inspectLive } from "./live.js";
import { acceptVersion, orderWebsite, requestUpdate } from "./portal.js";
import { answerQuestion } from "./reply.js";
import { configureDomain } from "./domain.js";
import { browserFailureCode } from "./failure-code.js";
import { checkedPage, login, screenshot, taskContext } from "./session.js";
import { nativeVersions, pageVersion } from "./software-versions.js";

export async function execute(task: BrowserTask): Promise<BrowserProof> {
  const proof: BrowserProof = {
    id: task.id,
    runId: task.runId,
    caseId: task.caseId,
    operation: task.operation,
    version: task.version,
    status: "FAILED",
    checkedAt: new Date().toISOString(),
    checks: [],
    images: [],
    error: null,
    software_versions: nativeVersions(),
  };
  let browser;
  try {
    browser = await chromium.launch(browserLaunchOptions());
    if (["preview", "review", "updated-preview"].includes(task.operation)) await inspectPreview(browser, task, proof);
    else if (task.operation === "live" || task.operation === "updated-live") await inspectLive(browser, task, proof);
    else {
      const context = await taskContext(browser, task, false);
      const errors: string[] = [];
      try {
        const page = await checkedPage(context, errors);
        try {
          await login(page, task);
          await pageVersion(page, proof, "portal");
          if (task.operation === "accept") await acceptVersion(page, task, proof);
          if (task.operation === "order") await orderWebsite(page, task, proof);
          if (task.operation === "domain") await configureDomain(page, task, proof);
          if (task.operation === "update") await requestUpdate(page, task, proof);
          if (task.operation === "reply") await answerQuestion(page, task, proof);
          assert.deepEqual(errors, [], "BROWSER_ERRORS");
        } catch (error) {
          if (task.operation === "domain") await screenshot(page, proof, "domain-failed").catch(() => undefined);
          throw error;
        }
      } finally {
        await context.close();
      }
    }
    proof.status = "PASSED";
  } catch (error) {
    proof.error = browserFailureCode(error) ?? "BROWSER_STEP_FAILED";
  } finally {
    await browser?.close();
    proof.checkedAt = new Date().toISOString();
  }
  return proof;
}
