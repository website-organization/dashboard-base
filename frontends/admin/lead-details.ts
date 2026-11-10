import type { TargetRecord } from "./generated/models/TargetRecord";
import type { TargetsApi } from "./generated/apis/TargetsApi";
import { objectDialog } from "./object-dialog";
import { objectFields } from "./object-fields";

export async function openLead(client: TargetsApi, identifier: number): Promise<void> {
  const response = await client.listTargets({ targetId: identifier });
  if (response.items.length !== 1) throw new Error("Lead nicht mehr verfügbar.");
  leadDetails(response.items[0]);
}

export function leadDetails(lead: TargetRecord, freelancer?: string): void {
  const consent = lead.consent_at ? new Date(lead.consent_at).toLocaleString("de-DE", { timeZone: "Europe/Berlin" }) : null;
  objectDialog(
    `Lead · ${lead.contact_person || lead.id}`,
    objectFields([
      ["Lead-ID", lead.id],
      ["Kontaktperson", lead.contact_person],
      ["URL", lead.url],
      ["E-Mail", lead.email],
      ["Telefonnummer", lead.phone_number],
      ["Freelancer", freelancer ?? lead.freelancer_id],
      ["Anrufstatus", lead.telephone_status],
      ["E-Mail-Einwilligung", lead.email_approved],
      ["Einwilligung erteilt am", consent],
      ["Kunden-ID", lead.customer_id],
      ["Vorschaustatus", lead.preview_status],
      ["Rechnung", lead.invoice_status],
      ["Bezahlt", lead.paid],
      ["Live", lead.live],
    ]),
  );
}
