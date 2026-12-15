import type { LeadDecisionChange } from "./generated/models/LeadDecisionChange";
import type { TargetRecord } from "./generated/models/TargetRecord";

const options = [
  ["DEFERRED", "Später bearbeiten"],
  ["REJECTED", "Angerufen, aber abgelehnt"],
  ["EMAIL_APPROVED", "Angerufen, E-Mail zugestimmt"],
  ["NOT_SUITABLE", "Anruf unnötig entschieden"],
] as const;

export function currentDecision(lead: TargetRecord): LeadDecisionChange["status"] | null {
  if (lead.telephone_status === "DEFERRED") return "DEFERRED";
  if (lead.telephone_status === "EMAIL_APPROVED" || lead.telephone_status === "REJECTED") return lead.telephone_status;
  return ["NOT_SUITABLE", "UNREACHABLE"].includes(lead.telephone_status) ? "NOT_SUITABLE" : null;
}

export function leadEditor(
  lead: TargetRecord,
  prefix: string,
  draft: LeadDecisionChange | undefined,
  changed: (decision: LeadDecisionChange) => void,
): HTMLElement {
  const fieldset = document.createElement("fieldset");
  fieldset.className = "lead-options";
  const legend = document.createElement("legend");
  legend.textContent = "Entscheidung";
  fieldset.append(legend);
  let selected = draft?.status ?? (prefix === "mobile" && lead.telephone_status === "DEFERRED" ? null : currentDecision(lead));
  for (const [status, label] of options) {
    const item = document.createElement("label");
    const radio = document.createElement("input");
    radio.type = "radio";
    radio.name = `${prefix}-decision-${lead.id}`;
    radio.value = status;
    radio.checked = selected === status;
    radio.addEventListener("click", () => {
      if (prefix === "desktop" && selected === status) {
        radio.checked = false;
        selected = null;
        changed({ target_id: lead.id, status: "NOT_CALLED", consent: false });
      }
    });
    radio.addEventListener("change", () => {
      if (radio.checked) {
        selected = status;
        changed({ target_id: lead.id, status, consent: status === "EMAIL_APPROVED" });
      }
    });
    item.append(radio, label);
    fieldset.append(item);
  }
  return fieldset;
}
