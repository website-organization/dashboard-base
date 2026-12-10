import type { LeadDecisionChange } from "./generated/models/LeadDecisionChange";
import type { TargetRecord } from "./generated/models/TargetRecord";
import { leadEditor } from "./lead-editor";
import { contactLink } from "./lead-links";
import { cell } from "../shared/elements";

export function leadTable(
  records: TargetRecord[],
  drafts: Map<number, LeadDecisionChange>,
  changed: (decision: LeadDecisionChange) => void,
): HTMLElement {
  const scroll = document.createElement("div");
  scroll.className = "table-scroll";
  scroll.tabIndex = 0;
  scroll.setAttribute("role", "region");
  scroll.setAttribute("aria-label", "Zugewiesene Kontakte");
  const table = document.createElement("table");
  const caption = table.createCaption();
  caption.textContent = "Ihre zugewiesenen Kontakte · Änderungen erst mit dem Speichern übernehmen";
  const header = table.createTHead().insertRow();
  for (const label of ["Website", "Kontaktperson", "E-Mail", "Telefon", "Entscheidung"]) {
    const heading = document.createElement("th");
    heading.scope = "col";
    heading.textContent = label;
    header.append(heading);
  }
  const body = table.createTBody();
  const pending = records.filter((lead) => ["NOT_CALLED", "DEFERRED"].includes(lead.telephone_status) || drafts.has(lead.id));
  pending.sort((a, b) => Number(a.telephone_status === "DEFERRED") - Number(b.telephone_status === "DEFERRED"));
  for (const lead of pending) {
    const row = body.insertRow();
    row.id = `desktop-lead-${lead.id}`;
    row.classList.toggle("lead-draft", drafts.has(lead.id));
    cell(row, "").append(contactLink(lead.url, "website"));
    cell(row, lead.contact_person);
    cell(row, "").append(contactLink(lead.email, "email"));
    cell(row, "").append(contactLink(lead.phone_number, "phone"));
    cell(row, "").append(leadEditor(lead, "desktop", drafts.get(lead.id), changed));
  }
  scroll.append(table);
  return scroll;
}
