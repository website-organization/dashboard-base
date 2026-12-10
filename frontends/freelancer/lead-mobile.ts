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
  close: () => void,
  message: string,
): HTMLElement {
  const card = document.createElement("section");
  card.className = "mobile-lead-card";
  const open = records.filter((row) => ["NOT_CALLED", "DEFERRED"].includes(row.telephone_status));
  open.sort((a, b) => Number(a.telephone_status === "DEFERRED") - Number(b.telephone_status === "DEFERRED"));
  const lead = open.find((row) => row.id === workflow.focus_target_id) ?? open[0];
  const dismiss = document.createElement("button");
  dismiss.type = "button";
  dismiss.className = "dialog-close lead-close secondary";
  dismiss.textContent = "×";
  dismiss.setAttribute("aria-label", "Lead-Karte schließen");
  dismiss.addEventListener("click", close);
  const heading = document.createElement("h2");
  heading.textContent = lead ? "Ihr nächster Kontakt" : "Alle zugewiesenen Kontakte bearbeitet";
  card.append(dismiss, heading);
  const status = document.createElement("p");
  status.id = "mobile-status";
  status.setAttribute("aria-live", "polite");
  status.textContent = message;
  card.append(status);
  if (lead) {
    card.dataset.targetId = String(lead.id);
    card.append(leadContact(lead), leadEditor(lead, "mobile", undefined, changed));
    if (lead.telephone_status === "DEFERRED") {
      const deferred = document.createElement("p");
      deferred.textContent = "Zur späteren Bearbeitung vorgemerkt.";
      card.append(deferred);
    }
  }
  const actions = document.createElement("div");
  actions.className = "actions";
  if (!lead) {
    const empty = document.createElement("p");
    empty.textContent = "Neue Leads können Sie in Ihrer Übersicht anfordern.";
    card.append(empty);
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
