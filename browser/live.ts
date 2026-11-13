import assert from "node:assert/strict";
import type { Browser } from "playwright";
import type { BrowserTask, BrowserProof } from "./protocol.js";
import { checkedPage, screenshot, taskContext } from "./session.js";
import { inspectUpdateContent } from "./update-content.js";
import { inspectUpdateVideo } from "./video-content.js";
import { inspectRequestedContent } from "./content-checks.js";

export async function inspectLive(browser: Browser, task: BrowserTask, proof: BrowserProof): Promise<void> {
  for (const mobile of [false, true]) {
    const context = await taskContext(browser, task, mobile);
    const errors: string[] = [];
    try {
      const page = await checkedPage(context, errors);
      const response = await page.goto(`https://live-${task.slug}.bievjucs-websites.de/`);
      assert.equal(response?.status(), 200, "LIVE_PAGE_FAILED");
      await inspectRequestedContent(page, task.contentChecks);
      if (task.operation === "updated-live") {
        await inspectUpdateContent(page, task);
        if (task.videoRequired) await inspectUpdateVideo(page, task);
      }
      await screenshot(page, proof, mobile ? "live-mobile" : "live-desktop");
      assert.deepEqual(errors, [], "BROWSER_ERRORS");
    } finally {
      await context.close();
    }
  }
  proof.checks.push("live_page_desktop_mobile");
  if (task.operation === "updated-live") {
    proof.checks.push("uploaded_image_preserved", "job_offer_rendered");
    if (task.videoRequired) proof.checks.push("uploaded_video_preserved", "uploaded_video_playable");
  }
}
