import { ProgressApi } from "./generated/apis/ProgressApi";
import { liveView, unchanged } from "../shared/live-view";
import { showError } from "../shared/elements";
import type { TargetRecord } from "./generated/models/TargetRecord";
import { TargetsApi } from "./generated/apis/TargetsApi";
import { objectDialog } from "./object-dialog";
import { objectFields } from "./object-fields";

export async function openLead(client: TargetsApi, identifier: number): Promise<void> {
  const response = await client.listTargets({ targetId: identifier });
  if (response.items.length !== 1) throw new Error("Lead nicht mehr verfügbar.");
  leadDetails(response.items[0], undefined, client);
}

export function leadDetails(lead: TargetRecord, freelancer?: string, client = new TargetsApi({})): void {
  const content = document.createElement("div");
  content.append(leadFields(lead, freelancer));
  const dialog = objectDialog(`Lead · ${lead.contact_person || lead.id}`, content);
  async function refresh(): Promise<void> {
    const response = await client.listTargets({ targetId: lead.id });
    if (!dialog.isConnected) return;
    const current = response.items[0];
    if (!current) {
      content.textContent = "Lead nicht mehr verfügbar.";
      return;
    }
    const owners = current.freelancer_id === null ? [] : await new ProgressApi({}).getProgress({ freelancerId: current.freelancer_id });
    if (!dialog.isConnected || unchanged(content, [current, owners])) return;
    content.replaceChildren(leadFields(current, owners[0]?.username));
    const heading = dialog.querySelector("h2");
    if (heading) heading.textContent = `Lead · ${current.contact_person || current.id}`;
  }
  liveView({ element: dialog, tables: ["targets", "lead_assignments", "users", "customers", "invoices", "payments", "domains"], refresh });
  void refresh().catch(showError);
}

function leadFields(lead: TargetRecord, freelancer?: string): HTMLElement {
  const consent = lead.consent_at ? new Date(lead.consent_at).toLocaleString("de-DE", { timeZone: "Europe/Berlin" }) : null;
  return objectFields([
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
  ]);
}
