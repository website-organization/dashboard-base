import assert from "node:assert/strict";
import type { Browser } from "playwright";
import type { BrowserTask, BrowserProof } from "./protocol.js";
import { checkedPage, screenshot, taskContext } from "./session.js";

export async function inspectLive(browser: Browser, task: BrowserTask, proof: BrowserProof): Promise<void> {
  for (const mobile of [false, true]) {
    const context = await taskContext(browser, task, mobile);
    const errors: string[] = [];
    try {
      const page = await checkedPage(context, errors);
      const response = await page.goto(`https://live-${task.slug}.bievjucs-websites.de/`);
      assert.equal(response?.status(), 200, "LIVE_PAGE_FAILED");
      if (task.operation === "updated-live")
        await page.getByText(`Mock-Update ${task.slug.slice(-2)} ${task.runId.slice(0, 6)}`, { exact: true }).waitFor();
      await screenshot(page, proof, mobile ? "live-mobile" : "live-desktop");
      assert.deepEqual(errors, [], "BROWSER_ERRORS");
    } finally {
      await context.close();
    }
  }
  proof.checks.push("live_page_desktop_mobile");
}
