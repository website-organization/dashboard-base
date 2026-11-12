import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import type { Page } from "playwright";
import type { BrowserTask } from "./protocol.js";
import { updateMarker } from "./update-content.js";

export function updateVideoName(task: BrowserTask): string {
  return `mock-update-${task.slug.slice(-2)}-${task.runId.slice(0, 6)}.mp4`;
}

export async function updateVideo(): Promise<Buffer> {
  return readFile("app/static/public/website-explainer.mp4");
}

export async function inspectUpdateVideo(page: Page, task: BrowserTask): Promise<void> {
  const selector = `video[aria-label="${updateMarker(task)} Video"]`;
  const video = page.locator(selector);
  await video.waitFor({ state: "visible" });
  assert.ok(await video.evaluate((node: HTMLVideoElement) => node.controls), "UPLOADED_VIDEO_CONTROLS_MISSING");
  await page
    .waitForFunction((value) => {
      const node = document.querySelector<HTMLVideoElement>(value);
      return node && node.readyState >= 2 && node.videoWidth > 0 && node.videoHeight > 0 && Number.isFinite(node.duration) && node.duration > 0;
    }, selector)
    .catch(() => {
      throw new Error("UPLOADED_VIDEO_NOT_DECODABLE");
    });
  const address = new URL(await video.evaluate((node: HTMLVideoElement) => node.currentSrc || node.src), page.url());
  assert.equal(address.origin, new URL(page.url()).origin, "UPLOADED_VIDEO_ORIGIN");
  const response = await page.request.get(address.href);
  assert.equal(response.status(), 200, "UPLOADED_VIDEO_FAILED");
  assert.equal(response.headers()["content-type"]?.split(";")[0], "video/mp4", "UPLOADED_VIDEO_FORMAT");
  assert.deepEqual(await response.body(), await updateVideo(), "UPLOADED_VIDEO_CHANGED");
  await video.scrollIntoViewIfNeeded();
  await video.evaluate(async (node: HTMLVideoElement) => {
    node.muted = true;
    await node.play().catch(() => {
      throw new Error("UPLOADED_VIDEO_PLAY_REJECTED");
    });
  });
  await page
    .waitForFunction((value) => {
      const node = document.querySelector<HTMLVideoElement>(value);
      return node && !node.paused && node.currentTime > 0.1 && node.error === null;
    }, selector)
    .catch(() => {
      throw new Error("UPLOADED_VIDEO_NOT_PLAYING");
    });
  await video.evaluate((node: HTMLVideoElement) => node.pause());
}
