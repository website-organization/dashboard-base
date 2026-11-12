import assert from "node:assert/strict";
import type { Page } from "playwright";
import type { LeadTask, LeadProof } from "./lead-protocol.js";
import { leadImage } from "./lead-session.js";
import { measureLeadStep } from "./lead-measurement.js";
import type { LeadProgressReporter } from "./lead-progress.js";

export async function freelancerFlow(page: Page, task: LeadTask, proof: LeadProof, report?: LeadProgressReporter): Promise<void> {
  const row = page.locator(`#desktop-lead-${task.targetIds[0]}`);
  await measureLeadStep(
    proof,
    "desktop_draft",
    async () => {
      await row.waitFor();
      await row.getByRole("radio", { name: "Angerufen, aber abgelehnt", exact: true }).check();
      await page.getByText("1 nicht gespeicherte Änderungen am Desktop.", { exact: true }).waitFor();
      const before = await page.request.get(task.origins[1] + "/api/leads");
      const records: unknown = await before.json();
      assert.ok(Array.isArray(records) && records.length === 2, "LEAD_SCOPE");
      assert.ok(
        records.every((record: { telephone_status: string }) => record.telephone_status === "NOT_CALLED"),
        "DRAFT_ALREADY_SAVED",
      );
    },
    report,
  );
  await measureLeadStep(
    proof,
    "desktop_saved",
    async () => {
      const saved = page.waitForResponse((response) => new URL(response.url()).pathname === "/api/leads/decisions");
      await page.getByRole("button", { name: "Änderungen speichern", exact: true }).click();
      assert.equal((await saved).status(), 200, "DESKTOP_SAVE_FAILED");
      await row.waitFor({ state: "detached" });
      await page.locator("#notice").getByText("1 Änderungen gespeichert.", { exact: true }).waitFor();
    },
    report,
  );
  await leadImage(page, proof, "lead-desktop");
  await page.setViewportSize({ width: 320, height: 844 });
  await page.getByRole("button", { name: "Leads abarbeiten", exact: true }).click();
  const card = page.locator("#lead-dialog");
  await card.getByText(task.marker + " Kontakt 2", { exact: true }).waitFor();
  const changed = () => page.waitForResponse((response) => new URL(response.url()).pathname === `/api/leads/${task.targetIds[1]}/status`);
  await measureLeadStep(
    proof,
    "mobile_saved",
    async () => {
      const response = changed();
      await card.getByRole("radio", { name: "Anruf unnötig entschieden", exact: true }).click();
      assert.equal((await response).status(), 200, "MOBILE_SAVE_FAILED");
      await card.getByRole("heading", { name: "Alle zugewiesenen Kontakte bearbeitet", exact: true }).waitFor();
    },
    report,
  );
  await measureLeadStep(
    proof,
    "mobile_undo",
    async () => {
      const undone = page.waitForResponse((result) => new URL(result.url()).pathname === "/api/leads/undo");
      await card.getByRole("button", { name: "Rückgängig", exact: true }).click();
      assert.equal((await undone).status(), 200, "MOBILE_UNDO_FAILED");
      await card.getByText(task.marker + " Kontakt 2", { exact: true }).waitFor();
    },
    report,
  );
  await measureLeadStep(
    proof,
    "mobile_resaved",
    async () => {
      const response = changed();
      await card.getByRole("radio", { name: "Angerufen, aber abgelehnt", exact: true }).click();
      assert.equal((await response).status(), 200, "MOBILE_RESAVE_FAILED");
      await card.getByRole("heading", { name: "Alle zugewiesenen Kontakte bearbeitet", exact: true }).waitFor();
    },
    report,
  );
  await leadImage(page, proof, "lead-mobile");
}

export async function adminLeadFlow(page: Page, task: LeadTask, proof: LeadProof, report?: LeadProgressReporter): Promise<void> {
  await measureLeadStep(
    proof,
    "admin_processed",
    async () => {
      await page.getByRole("tab", { name: "Leads", exact: true }).click();
      await page.getByRole("tab", { name: "Bearbeitete Leads", exact: true }).click();
      await page.locator("#search").fill(task.marker);
      const response = page.waitForResponse(
        (result) => new URL(result.url()).pathname === "/api/targets" && new URL(result.url()).searchParams.get("search") === task.marker,
      );
      await page.locator('#filters button[type="submit"]').click();
      assert.equal((await response).status(), 200, "ADMIN_LEADS_FAILED");
      await page.locator("#targets tr").nth(1).waitFor();
      const rows = page.locator("#targets tr");
      assert.equal(await rows.count(), 2, "ADMIN_OWN_ROWS");
      assert.ok(
        (await rows.allTextContents()).every((text) => text.includes("REJECTED")),
        "ADMIN_WRONG_STATUS",
      );
      await rows
        .first()
        .getByRole("button", { name: task.marker + " Kontakt 1", exact: true })
        .click();
      const dialog = page.getByRole("dialog");
      assert.equal(await dialog.locator("dt").count(), 14, "LEAD_OBJECT_INCOMPLETE");
      await page.keyboard.press("Escape");
    },
    report,
  );
  await leadImage(page, proof, "lead-admin");
}
