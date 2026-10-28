import type { MailApi } from "./generated/apis/MailApi";
import type { MailRecovery } from "./generated/models/MailRecovery";
import { element, onAction } from "../shared/elements";

const messages: Record<MailRecovery["state"], string> = {
  SENT: "Versand bei Gmail bestätigt. Es wird keine weitere E-Mail gesendet.",
  DRAFT: "Ein unveränderter Entwurf ist vorhanden. Prüfe vor einer Freigabe in Gmail, ob die E-Mail bereits gesendet wurde.",
  MISSING: "Kein passender Entwurf gefunden. Der Versandstatus bleibt unklar. Später erneut abgleichen.",
  CHANGED: "Postfach oder Nachrichteninhalt stimmt nicht mit dem gespeicherten Versand überein. Keine Wiederaufnahme möglich.",
  CONTEXT_CHANGED: "Empfänger oder Freigabe hat sich geändert. Keine Wiederaufnahme möglich.",
  RESUMED: "Der vorhandene Versandauftrag wurde erneut freigegeben.",
};

export function mailRecovery(client: MailApi, changed: () => Promise<void>): (identifier: number) => Promise<void> {
  let current: number | null = null;
  let revision = 0;
  let snapshot: MailRecovery | null = null;
  function clear(): void {
    snapshot = null;
    element<HTMLFormElement>("#mail-recovery-resume").hidden = true;
    element<HTMLInputElement>("#mail-confirm-unsent").checked = false;
  }
  function render(record: MailRecovery): void {
    snapshot = record;
    element("#mail-recovery-state").textContent = messages[record.state];
    element("#mail-recovery-sender").textContent = record.sender;
    element("#mail-recovery-recipient").textContent = record.recipient;
    element("#mail-recovery-message").textContent = record.message_id;
    const format = (date: string): string => new Date(date).toLocaleString("de-DE", { timeZoneName: "short" });
    element("#mail-recovery-checked").textContent = format(record.checked_at);
    element<HTMLAnchorElement>("#mail-recovery-gmail").href = record.gmail_url;
    element("#mail-recovery-resume").hidden = !record.can_resume;
    element("#mail-recovery-expiry").textContent = record.expires_at ? `Bestätigung möglich bis ${format(record.expires_at)}.` : "";
  }
  async function check(): Promise<void> {
    if (current === null) return;
    const requested = ++revision;
    clear();
    element("#mail-recovery-state").textContent = "Gmail wird abgeglichen …";
    const record = await client.checkMailDelivery({ deliveryId: current, body: {} });
    if (requested !== revision) return;
    render(record);
    await changed();
  }
  onAction("#mail-recovery-check", check);
  onAction("#mail-recovery-close", () => {
    revision++;
    current = null;
    clear();
    element("#mail-recovery").hidden = true;
    return Promise.resolve();
  });
  onAction("#mail-recovery-resume", async () => {
    if (current === null || !snapshot?.resume_token || !element<HTMLInputElement>("#mail-confirm-unsent").checked) {
      throw new Error("Bitte den fehlenden Versand zuerst in Gmail prüfen und ausdrücklich bestätigen.");
    }
    if (!snapshot.expires_at || new Date(snapshot.expires_at).getTime() <= Date.now()) {
      clear();
      throw new Error("Die Versandprüfung ist abgelaufen. Bitte erneut abgleichen.");
    }
    const identifier = current;
    const token = snapshot.resume_token;
    const requested = ++revision;
    clear();
    const record = await client.resumeMailDelivery({ deliveryId: identifier, mailResumeRequest: { resume_token: token, confirmed_unsent: true } });
    if (requested !== revision) return;
    render(record);
    await changed();
  });
  return async (identifier) => {
    current = identifier;
    element("#mail-recovery").hidden = false;
    element("#mail-recovery").scrollIntoView({ block: "start" });
    for (const name of ["sender", "recipient", "message", "checked"]) element(`#mail-recovery-${name}`).textContent = "";
    element<HTMLAnchorElement>("#mail-recovery-gmail").href = "#mail-recovery";
    await check();
  };
}
