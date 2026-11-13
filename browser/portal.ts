import assert from "node:assert/strict";
import type { Page } from "playwright";
import type { BrowserTask, BrowserProof } from "./protocol.js";
import { portal, screenshot } from "./session.js";
import { updateImage, updateImageName, updateJobText, updateMarker } from "./update-content.js";
import { updateVideo, updateVideoName } from "./video-content.js";

export async function currentVersion(page: Page, task: BrowserTask): Promise<void> {
  const response = await page.request.get(portal + "/portal/state");
  assert.equal(response.status(), 200, "PORTAL_STATE_FAILED");
  const state: unknown = await response.json();
  assert.ok(typeof state === "object" && state !== null && "preview_version" in state, "PORTAL_STATE_INVALID");
  assert.equal(state.preview_version, task.version, "PORTAL_VERSION_CHANGED");
}

export async function acceptVersion(page: Page, task: BrowserTask, proof: BrowserProof): Promise<void> {
  const result = await page.request.get(portal + "/portal/state");
  const value: unknown = await result.json();
  const accepted = typeof value === "object" && value !== null && "accepted_version" in value && value.accepted_version === task.version;
  if (!accepted) {
    await currentVersion(page, task);
    const form = page.locator("#accept-preview");
    await form.waitFor({ state: "visible" });
    await form.locator('[name="confirmed"]').check();
    const [response] = await Promise.all([
      page.waitForResponse((response) => response.url() === portal + "/portal/accept" && response.request().method() === "POST"),
      form.locator('button[type="submit"]').click(),
    ]);
    assert.equal(response.status(), 200, "ACCEPTANCE_FAILED");
  }
  const state = (await (await page.request.get(portal + "/portal/state")).json()) as unknown;
  assert.ok(
    typeof state === "object" && state !== null && "accepted_version" in state && state.accepted_version === task.version,
    "ACCEPTED_VERSION_NOT_SAVED",
  );
  if ("ordering_url" in state && typeof state.ordering_url === "string") {
    const destination = new URL(state.ordering_url, portal);
    assert.equal(destination.origin, portal, "ORDER_HANDOFF_ORIGIN");
    if (accepted) await page.goto(destination.href);
    await page.waitForURL(destination.href);
    await page.locator('form[action$="/orders"]').waitFor();
  } else await page.getByText("Diesen Stand haben Sie angenommen.", { exact: false }).waitFor();
  const direct = await page.request.get(`https://vorschau.${task.slug}.bievjucs-websites.de/`, {
    headers: { Authorization: "Bearer " + task.customerCode },
    maxRedirects: 0,
  });
  assert.equal(direct.status(), 403, "ACCEPTED_PREVIEW_NOT_CLOSED");
  proof.checks.push("exact_customer_version_accepted", "accepted_preview_closed");
  await screenshot(page, proof, "portal-accepted");
}

export async function orderWebsite(page: Page, task: BrowserTask, proof: BrowserProof): Promise<void> {
  await page.getByRole("link", { name: "Bestellung & Rechnung" }).click();
  const form = page.locator('form[action$="/orders"]');
  if (!(await form.count())) {
    const response = await page.request.get(portal + "/api/customers/" + task.customerCode);
    assert.equal(response.status(), 200, "ORDER_STATE_FAILED");
    const value: unknown = await response.json();
    assert.ok(typeof value === "object" && value !== null && "billing" in value && value.billing !== null, "ORDER_NOT_CONFIRMED");
    await page.getByRole("heading", { name: "Ihr Status" }).waitFor();
    proof.checks.push("confirmed_order_submitted");
    await screenshot(page, proof, "order-requested");
    return;
  }
  await form.waitFor({ state: "visible" });
  for (const [name, value] of Object.entries({
    company_name: "Kontrollierter Mock-Betrieb " + task.slug.slice(-2),
    street: "Beispielgasse 11",
    postal_code: "00000",
    city: "Musterstadt",
    country_code: "DE",
    email: `bievjucs.websites+target-mock-${task.slug.slice(-2)}@gmail.com`,
  }))
    await form.locator(`[name="${name}"]`).fill(value);
  await form.locator('[name="confirmed"]').check();
  await Promise.all([page.waitForURL(/\/customer\/[A-Za-z0-9_-]{10}$/), form.getByRole("button", { name: "Rechnung anfordern" }).click()]);
  await form.waitFor({ state: "detached" });
  proof.checks.push("confirmed_order_submitted");
  await screenshot(page, proof, "order-requested");
}

export async function requestUpdate(page: Page, task: BrowserTask, proof: BrowserProof): Promise<void> {
  const marker = updateMarker(task);
  const prompt =
    `Ergänze auf der Startseite unter der Hauptüberschrift den sichtbaren Satz „${marker}“. ` +
    `Füge das angehängte Bild unverändert mit dem Alternativtext „${marker} Grafik“ als sichtbares Bild hinzu. ` +
    (task.videoRequired
      ? `Binde das angehängte MP4 unverändert als sichtbares lokales Video mit controls und aria-label „${marker} Video“ ein. `
      : "") +
    `Ergänze einen Bereich Stellenangebot mit dem wörtlichen Text „${updateJobText(task)}“. ` +
    "Erhalte alle anderen Inhalte und Funktionen." +
    (task.slug === "target-mock-site-03"
      ? " Füge einen zusätzlichen eigenen Absatz und ein zusätzliches Bild hinzu. " +
        "Frühere Mock-Update-Texte und -Bilder müssen unverändert sichtbar bleiben."
      : "");
  if (!(await page.locator("#portal-requests").getByText(prompt, { exact: true }).count())) {
    await page.locator("#prompt").fill(prompt);
    await page
      .locator('#composer [name="attachments"]')
      .setInputFiles([
        { name: updateImageName(task), mimeType: "image/png", buffer: await updateImage(page, task) },
        ...(task.videoRequired ? [{ name: updateVideoName(task), mimeType: "video/mp4", buffer: await updateVideo() }] : []),
      ]);
    const [response] = await Promise.all([
      page.waitForResponse((response) => response.url() === portal + "/portal/updates" && response.request().method() === "POST"),
      page.locator("#composer").getByRole("button", { name: "Änderung beauftragen ↗" }).click(),
    ]);
    assert.equal(response.status(), 202, "PORTAL_UPDATE_FAILED");
  }
  await page.locator("#portal-requests").getByText(prompt).waitFor();
  const attachment = page.locator("#portal-requests").getByRole("link", { name: updateImageName(task), exact: true });
  await attachment.waitFor();
  const address = new URL((await attachment.getAttribute("href")) ?? "", portal);
  assert.equal(address.origin, portal, "PORTAL_ATTACHMENT_ORIGIN");
  const response = await page.request.get(address.href);
  assert.equal(response.status(), 200, "PORTAL_ATTACHMENT_FAILED");
  assert.deepEqual(await response.body(), await updateImage(page, task), "PORTAL_ATTACHMENT_CHANGED");
  if (task.videoRequired) {
    const clip = page.locator("#portal-requests").getByRole("link", { name: updateVideoName(task), exact: true });
    await clip.waitFor();
    const clipAddress = new URL((await clip.getAttribute("href")) ?? "", portal);
    assert.equal(clipAddress.origin, portal, "PORTAL_VIDEO_ORIGIN");
    const uploadedVideo = await page.request.get(clipAddress.href);
    assert.equal(uploadedVideo.status(), 200, "PORTAL_VIDEO_FAILED");
    assert.deepEqual(await uploadedVideo.body(), await updateVideo(), "PORTAL_VIDEO_CHANGED");
  }
  proof.checks.push("actual_portal_update_submitted", "actual_portal_image_uploaded");
  if (task.videoRequired) proof.checks.push("actual_portal_video_uploaded");
  await screenshot(page, proof, "portal-update-requested");
}
