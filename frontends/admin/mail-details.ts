import { liveView, unchanged } from "../shared/live-view";
import type { MailApi } from "./generated/apis/MailApi";
import { objectDialog } from "./object-dialog";
import { objectFields } from "./object-fields";
import { actionLink } from "./action-link";

export async function mailDetails(client: MailApi, identifier: number, recover?: () => Promise<void>): Promise<void> {
  const body = document.createElement("div");
  body.textContent = "Nachricht wird geladen …";
  const dialog = objectDialog("E-Mail", body);
  async function refresh(): Promise<void> {
    try {
      const message = await client.getMailDelivery({ deliveryId: identifier });
      if (!dialog.isConnected || unchanged(body, message)) return;
      const delivery = message.delivery;
      body.replaceChildren(
        objectFields([
          ["Betreff", message.subject],
          ["Absender", message.sender],
          ["Empfänger", delivery.recipient],
          ["Kunden-ID", delivery.customer_id],
          ["Nachrichtenkennung", delivery.message_id],
          ["Versandstatus", delivery.status],
          ["Zeitpunkt", new Date(delivery.sent_at ?? delivery.created_at).toLocaleString("de-DE", { timeZone: "Europe/Berlin" })],
        ]),
      );
      const text = document.createElement("pre");
      text.textContent = message.text || "Kein Nachrichtentext vorhanden.";
      body.append(text);
      if (recover && (delivery.status === "UNCERTAIN" || delivery.status === "SENDING")) {
        body.append(
          actionLink("Versandstatus klären", async () => {
            dialog.close();
            await recover();
          }),
        );
      }
      if (message.attachments.length) {
        const heading = document.createElement("h3");
        heading.textContent = "Anhänge";
        const files = document.createElement("ul");
        for (const attachment of message.attachments) {
          const file = document.createElement("li");
          file.textContent = `${attachment.filename} · ${attachment.content_type} · ${attachment.size} Bytes`;
          if (attachment.url) {
            const link = document.createElement("a");
            link.href = attachment.url;
            link.target = "_blank";
            link.rel = "noopener noreferrer";
            link.textContent = "PDF ansehen";
            file.append(" · ", link);
          }
          files.append(file);
        }
        body.append(heading, files);
      }
    } catch (error) {
      if (dialog.isConnected) body.textContent = error instanceof Error ? error.message : "Nachricht konnte nicht geladen werden.";
      throw error;
    }
  }
  liveView({ element: dialog, tables: ["mail_deliveries"], refresh });
  await refresh();
}
