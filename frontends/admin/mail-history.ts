import { liveView, unchanged } from "../shared/live-view";
import type { MailApi } from "./generated/apis/MailApi";
import type { MailDeliveryRecord } from "./generated/models/MailDeliveryRecord";
import { actionLink } from "./action-link";
import { mailDetails } from "./mail-details";
import { objectDialog } from "./object-dialog";

export async function mailHistory(client: MailApi, identifier: string): Promise<void> {
  const content = document.createElement("div");
  content.textContent = "Versandte Nachrichten werden geladen …";
  const dialog = objectDialog("Versandte E-Mails", content);
  async function refresh(): Promise<void> {
    try {
      const records: MailDeliveryRecord[] = [];
      let page = 1;
      let total = 0;
      do {
        const response = await client.listMailDeliveries({ customerId: identifier, status: "SENT", pageSize: 100, page });
        if (!dialog.isConnected) return;
        if (!response.items.length && records.length < response.total) throw new Error("Die Versandliste wurde geändert. Bitte erneut öffnen.");
        records.push(...response.items);
        total = response.total;
        page++;
      } while (records.length < total);
      records.sort((a, b) => (a.sent_at ?? a.created_at).localeCompare(b.sent_at ?? b.created_at) || a.id - b.id);
      if (unchanged(content, records)) return;
      content.textContent = records.length ? "" : "Noch keine E-Mails versendet.";
      const list = document.createElement("ol");
      for (const record of records) {
        const item = document.createElement("li");
        const sent = new Date(record.sent_at ?? record.created_at).toLocaleString("de-DE", { timeZone: "Europe/Berlin" });
        item.append(
          document.createTextNode(`${sent} · `),
          actionLink(record.message_id, () => mailDetails(client, record.id)),
        );
        list.append(item);
      }
      content.append(list);
    } catch (error) {
      if (dialog.isConnected) content.textContent = "Versandte E-Mails konnten nicht geladen werden.";
      throw error;
    }
  }
  liveView({ element: dialog, tables: ["mail_deliveries", "customers"], refresh });
  await refresh();
}
