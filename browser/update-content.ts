import assert from "node:assert/strict";
import type { Page } from "playwright";
import type { BrowserTask } from "./protocol.js";

export function updateMarker(task: BrowserTask): string {
  const cycle = task.slug === "target-mock-site-03" ? ` ${task.version.split(":")[0]}` : "";
  return `Mock-Update ${task.slug.slice(-2)} ${task.runId.slice(0, 6)}${cycle}`;
}

export function updateImageName(task: BrowserTask): string {
  const cycle = task.slug === "target-mock-site-03" ? `-${task.version.split(":")[0]}` : "";
  return `mock-update-${task.slug.slice(-2)}-${task.runId.slice(0, 6)}${cycle}.png`;
}

export function updateJobText(task: BrowserTask): string {
  return `Fiktive Teststelle ${task.slug.slice(-2)} ${task.runId.slice(0, 6)}: Website-Pflege, keine echten Bewerbungen.`;
}

export async function updateImage(page: Page, task: BrowserTask): Promise<Buffer> {
  const data = await page.evaluate((marker) => {
    const canvas = document.createElement("canvas");
    canvas.width = 640;
    canvas.height = 180;
    const drawing = canvas.getContext("2d");
    if (!drawing) throw new Error("IMAGE_CANVAS_UNAVAILABLE");
    drawing.fillStyle = "#143d31";
    drawing.fillRect(0, 0, 640, 180);
    drawing.fillStyle = "#d4ff72";
    drawing.fillRect(24, 24, 16, 132);
    drawing.font = "bold 28px monospace";
    drawing.fillText(marker, 64, 85);
    drawing.font = "18px monospace";
    drawing.fillText("Kontrolliertes eigenes Testbild", 64, 120);
    return canvas.toDataURL("image/png");
  }, updateMarker(task));
  return Buffer.from(data.split(",")[1], "base64");
}

export async function inspectUpdateContent(page: Page, task: BrowserTask): Promise<void> {
  await page.getByText(updateMarker(task), { exact: true }).waitFor();
  await page.getByText(updateJobText(task), { exact: true }).waitFor();
  const image = page.getByAltText(`${updateMarker(task)} Grafik`, { exact: true });
  await image.waitFor();
  const address = new URL((await image.getAttribute("src")) ?? "", page.url());
  assert.equal(address.origin, new URL(page.url()).origin, "UPLOADED_IMAGE_ORIGIN");
  const response = await page.request.get(address.href);
  assert.equal(response.status(), 200, "UPLOADED_IMAGE_FAILED");
  assert.equal(response.headers()["content-type"]?.split(";")[0], "image/png", "UPLOADED_IMAGE_FORMAT");
  assert.deepEqual(await response.body(), await updateImage(page, task), "UPLOADED_IMAGE_CHANGED");
}
