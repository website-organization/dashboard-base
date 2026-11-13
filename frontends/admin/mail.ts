import { unchanged } from "../shared/live-view";
import type { MailApi } from "./generated/apis/MailApi";
import type { AdminCustomersApi } from "./generated/apis/AdminCustomersApi";
import type { MailDeliveryRecord } from "./generated/models/MailDeliveryRecord";
import { cell, element, onAction } from "../shared/elements";
import { actionLink } from "./action-link";
import { customerDetails } from "./customer-details";
import { mailDetails } from "./mail-details";
import { mailRecovery } from "./mail-recovery";

const states: Record<MailDeliveryRecord["status"], string> = {
  PREPARED: "Vorbereitet",
  SENDING: "Wird gesendet",
  UNCERTAIN: "Versandstatus unklar",
  SENT: "Versand bestätigt",
};

export function mailTable(client: MailApi, customers: AdminCustomersApi): () => Promise<void> {
  let page = 1;
  let total = 0;
  let revision = 0;
  const recover = mailRecovery(client, refresh);
  async function refresh(): Promise<void> {
    const requested = ++revision;
    const value = element<HTMLSelectElement>("#mail-status").value;
    const response = await client.listMailDeliveries({
      page,
      customerId: element<HTMLInputElement>("#mail-customer").value.trim() || undefined,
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
    if (unchanged(body, [page, response])) return;
    body.replaceChildren();
    for (const message of response.items) {
      const row = body.insertRow();
      row.id = `admin-mail-${message.id}`;
      row.insertCell().append(actionLink(message.customer_id, () => customerDetails(customers, message.customer_id)));
      cell(row, message.template === "PREVIEW" ? "Vorschaulink" : message.template === "INVOICE" ? "Rechnung" : "Sonstiges");
      cell(row, message.recipient);
      const format = (date: string): string => new Date(date).toLocaleString("de-DE", { timeZoneName: "short" });
      cell(row, message.sent_at ? `Bestätigt: ${format(message.sent_at)}` : `Vorbereitet: ${format(message.created_at)}`);
      row.insertCell().append(actionLink(message.message_id, () => mailDetails(client, message.id, () => recover(message.id))));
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
