import type { LeadDecisionChange } from "./generated/models/LeadDecisionChange";
import type { LeadWorkflow } from "./generated/models/LeadWorkflow";
import type { TargetRecord } from "./generated/models/TargetRecord";
import { leadEditor } from "./lead-editor";
import { leadContact } from "./lead-links";

export function mobileLead(
  records: TargetRecord[],
  workflow: LeadWorkflow,
  changed: (decision: LeadDecisionChange) => void,
  undo: () => void,
  reserve: () => void,
): HTMLElement {
  const card = document.createElement("section");
  card.className = "mobile-lead-card";
  const lead = records.find((row) => row.id === workflow.focus_target_id) ?? records.find((row) => row.telephone_status === "NOT_CALLED");
  const heading = document.createElement("h2");
  heading.textContent = lead ? "Ihr nächster Kontakt" : "Alle zugewiesenen Kontakte bearbeitet";
  card.append(heading);
  if (lead) {
    card.dataset.targetId = String(lead.id);
    card.append(leadContact(lead), leadEditor(lead, "mobile", undefined, changed));
  }
  const actions = document.createElement("div");
  actions.className = "actions";
  if (!lead) {
    const next = document.createElement("button");
    next.type = "button";
    next.id = "reserve-mobile";
    next.textContent = "10 neue Leads";
    next.addEventListener("click", reserve);
    actions.append(next);
  }
  if (workflow.undo_target_id !== null) {
    const previous = document.createElement("button");
    previous.type = "button";
    previous.id = "undo-mobile";
    previous.className = "secondary";
    previous.textContent = "Rückgängig";
    previous.addEventListener("click", undo);
    actions.append(previous);
  }
  card.append(actions);
  return card;
}
