import type { TargetRecord } from "./generated/models/TargetRecord";
import { cell, showError } from "../shared/elements";
import { leadDetails } from "./lead-details";

export type LeadWorkflow = "UNASSIGNED" | "ASSIGNED" | "PROCESSED";

export function leadColumns(workflow: LeadWorkflow): string[] {
  return workflow === "UNASSIGNED"
    ? ["Kontaktperson", "URL", "Email", "Telefonnummer"]
    : workflow === "ASSIGNED"
      ? ["Freelancer", "Kontaktperson", "URL", "Email", "Telefonnummer"]
      : ["Freelancer", "Kontaktperson", "Anrufstatus", "Rechnung", "Bezahlt", "Live"];
}

export function leadRow(row: HTMLTableRowElement, lead: TargetRecord, workflow: LeadWorkflow, freelancer?: string): void {
  if (workflow !== "UNASSIGNED") cell(row, freelancer ?? lead.freelancer_id);
  const contact = document.createElement("button");
  contact.type = "button";
  contact.className = "link-button";
  contact.textContent = lead.contact_person || `Lead ${lead.id}`;
  contact.addEventListener("click", () => {
    try {
      leadDetails(lead, freelancer);
    } catch (error) {
      showError(error);
    }
  });
  row.insertCell().append(contact);
  const values =
    workflow === "PROCESSED"
      ? [lead.telephone_status, lead.invoice_status, lead.paid ? "Ja" : "Nein", lead.live ? "Ja" : "Nein"]
      : [lead.url, lead.email, lead.phone_number];
  for (const value of values) cell(row, value);
}
