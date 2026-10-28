import type { MailApi } from "./generated/apis/MailApi";
import type { JobsApi } from "./generated/apis/JobsApi";
import type { MailDeliveryRecord } from "./generated/models/MailDeliveryRecord";
import { cell, element, onAction } from "../shared/elements";
import { mailError } from "./mail-errors";
import { mailRecovery } from "./mail-recovery";

const states: Record<MailDeliveryRecord["status"], string> = {
  PREPARED: "Vorbereitet",
  SENDING: "Wird gesendet",
  UNCERTAIN: "Versandstatus unklar",
  SENT: "Versand bestätigt",
};

export function mailTable(client: MailApi, jobs: JobsApi): () => Promise<void> {
  let page = 1;
  let total = 0;
  let revision = 0;
  const recover = mailRecovery(client, refresh);
  async function refresh(): Promise<void> {
    const requested = ++revision;
    const value = element<HTMLSelectElement>("#mail-status").value;
    const response = await client.listMailDeliveries({
      page,
      pageSize: 25,
      status: Object.keys(states).find((status): status is MailDeliveryRecord["status"] => status === value),
    });
    if (requested !== revision) return;
    total = response.total;
    if (page > 1 && (page - 1) * 25 >= total) {
      page = Math.max(1, Math.ceil(total / 25));
      await refresh();
      return;
    }
    const body = element<HTMLTableSectionElement>("#mail-deliveries");
    body.replaceChildren();
    for (const message of response.items) {
      const row = body.insertRow();
      cell(row, `${message.id} · ${message.customer_id}`);
      cell(row, message.template === "PREVIEW" ? "Vorschau / Angebot" : "Rechnung");
      cell(row, message.recipient);
      cell(row, `${states[message.status]}${message.last_error ? " · " + mailError(message.last_error) : ""}`);
      const format = (date: string): string => new Date(date).toLocaleString("de-DE", { timeZoneName: "short" });
      cell(row, message.sent_at ? `Bestätigt: ${format(message.sent_at)}` : `Vorbereitet: ${format(message.created_at)}`);
      cell(row, message.message_id);
      const actions = row.insertCell();
      if (message.status === "UNCERTAIN" || message.status === "SENDING") {
        const check = document.createElement("button");
        check.type = "button";
        check.id = `mail-check-${message.id}`;
        check.textContent = "Versandstatus klären";
        actions.append(check);
        onAction(`#${check.id}`, () => recover(message.id));
      } else if (message.job_status === "FAILED" && message.job_id !== null && message.status !== "SENT") {
        const retry = document.createElement("button");
        retry.type = "button";
        retry.id = `mail-retry-${message.id}`;
        retry.textContent = "Erneut verarbeiten";
        actions.append(retry);
        onAction(`#${retry.id}`, async () => {
          if (message.job_id !== null) await jobs.retryJob({ jobId: message.job_id });
          await refresh();
        });
      }
    }
    element("#mail-empty").hidden = total !== 0;
    element("#mail-page").textContent = `Seite ${page} · ${total} Nachrichten`;
    element<HTMLButtonElement>("#mail-previous").disabled = page === 1;
    element<HTMLButtonElement>("#mail-next").disabled = page * 25 >= total;
  }
  onAction("#refresh-mail", refresh);
  onAction("#mail-filters", async () => {
    page = 1;
    await refresh();
  });
  onAction("#mail-previous", async () => {
    if (page > 1) page--;
    await refresh();
  });
  onAction("#mail-next", async () => {
    if (page * 25 < total) page++;
    await refresh();
  });
  return refresh;
}
