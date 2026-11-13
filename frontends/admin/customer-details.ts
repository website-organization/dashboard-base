import { liveView, unchanged } from "../shared/live-view";
import type { AdminCustomersApi } from "./generated/apis/AdminCustomersApi";
import { customerCategories, livePreparationStatus } from "./customer-stages";
import { objectDialog } from "./object-dialog";
import { objectFields } from "./object-fields";

export async function customerDetails(client: AdminCustomersApi, identifier: string): Promise<void> {
  const body = document.createElement("div");
  body.textContent = "Kundenstand wird geladen …";
  const dialog = objectDialog("Kunde", body);
  async function refresh(): Promise<void> {
    try {
      const record = await client.getAdminCustomer({ customerId: identifier });
      if (!dialog.isConnected || unchanged(body, record)) return;
      body.replaceChildren(
        objectFields([
          ["Kunden-ID", record.customer_id],
          ["Bearbeitungsstand", customerCategories[record.category]],
          ["Kontaktperson", record.contact_person],
          ["Lead-ID", record.target_id],
          ["URL", record.source_url],
          ["E-Mail", record.email],
          ["Telefonnummer", record.phone_number],
          ["Website", record.slug],
          ["Domain", record.domain],
          ["Domainstatus", livePreparationStatus(record.domain_status)],
          ["Rechnungsstatus", record.invoice_status],
          ["Live seit", record.live_published_at ? new Date(record.live_published_at).toLocaleString("de-DE") : null],
        ]),
      );
      if (record.billing) {
        const billing = record.billing;
        body.append(
          objectFields([
            ["Unternehmen", billing.company_name],
            ["Straße", billing.street],
            ["PLZ", billing.postal_code],
            ["Ort", billing.city],
            ["Land", billing.country_code],
            ["Rechnungs-E-Mail", billing.email],
          ]),
        );
      }
      for (const sent of record.documents) {
        const link = document.createElement("a");
        link.href = sent.url;
        link.textContent = sent.filename;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        const paragraph = document.createElement("p");
        paragraph.append(link);
        body.append(paragraph);
      }
    } catch (error) {
      if (dialog.isConnected) body.textContent = error instanceof Error ? error.message : "Kunde konnte nicht geladen werden.";
      throw error;
    }
  }
  liveView({ element: dialog, tables: ["customers", "targets", "invoices", "domains", "customer_orders", "mail_deliveries", "jobs"], refresh });
  await refresh();
}
