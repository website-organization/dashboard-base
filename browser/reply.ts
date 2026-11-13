import assert from "node:assert/strict";
import type { Page } from "playwright";
import type { BrowserProof, BrowserTask } from "./protocol.js";
import { portal, screenshot } from "./session.js";

export async function answerQuestion(page: Page, task: BrowserTask, proof: BrowserProof): Promise<void> {
  assert.ok(task.replyTo, "TASK_REPLY_SCOPE");
  const prompt =
    "Bitte erhalten Sie alle vorhandenen Inhalte und Funktionen. Alle Texte, Links, Bilder und Formulare sollen auf Desktop und Mobil " +
    "vollständig erreichbar bleiben. Falls die Inhalte nicht auf den Bildschirm passen, muss vertikales Scrollen möglich bleiben. " +
    `Ergänzen Sie einen sichtbaren Absatz mit dem Satz: Geklärte Änderung ${task.runId.slice(0, 6)} ${task.replyTo}.`;
  const question = page.locator(`#portal-requests [data-entry="${task.replyTo}"]`);
  const answer = page.locator("#portal-requests").getByText(prompt, { exact: true });
  if (!(await answer.count())) {
    await question.locator("[data-question-text]").waitFor({ state: "visible" });
    const form = question.locator("form");
    await form.locator('[name="prompt"]').fill(prompt);
    const [response] = await Promise.all([
      page.waitForResponse((response) => response.url() === portal + "/portal/updates" && response.request().method() === "POST"),
      form.locator('button[type="submit"]').click(),
    ]);
    assert.equal(response.status(), 202, "PORTAL_REPLY_FAILED");
  }
  await answer.waitFor();
  await question.getByText("Antwort erhalten", { exact: true }).waitFor();
  proof.checks.push("actual_portal_reply_submitted");
  await screenshot(page, proof, "portal-reply-requested");
}
