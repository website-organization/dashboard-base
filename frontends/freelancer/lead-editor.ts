import type { LeadDecisionChange } from "./generated/models/LeadDecisionChange";
import type { TargetRecord } from "./generated/models/TargetRecord";

const options = [
  ["REJECTED", "Angerufen, aber abgelehnt"],
  ["EMAIL_APPROVED", "Angerufen, E-Mail zugestimmt"],
  ["NOT_SUITABLE", "Anruf unnötig entschieden"],
] as const;

export function currentDecision(lead: TargetRecord): LeadDecisionChange["status"] | null {
  if (lead.telephone_status === "EMAIL_APPROVED" || lead.telephone_status === "REJECTED") return lead.telephone_status;
  return ["NOT_SUITABLE", "UNREACHABLE"].includes(lead.telephone_status) ? "NOT_SUITABLE" : null;
}

export function leadEditor(
  lead: TargetRecord,
  prefix: string,
  draft: LeadDecisionChange | undefined,
  changed: (decision: LeadDecisionChange) => void,
): HTMLElement {
  const wrapper = document.createElement("div");
  const fieldset = document.createElement("fieldset");
  fieldset.className = "lead-options";
  const legend = document.createElement("legend");
  legend.textContent = "Entscheidung";
  fieldset.append(legend);
  const mediaLabel = document.createElement("label");
  mediaLabel.className = "lead-media";
  mediaLabel.textContent = "Freigegebene Medien (optional)";
  const media = document.createElement("textarea");
  media.id = `${prefix}-media-${lead.id}`;
  media.maxLength = 4000;
  media.rows = 2;
  media.placeholder = "Keine Medien";
  media.value = draft?.media_consent ?? lead.media_consent ?? "";
  mediaLabel.append(media);
  const selected = draft?.status ?? currentDecision(lead);
  const radios: HTMLInputElement[] = [];
  function value(status: LeadDecisionChange["status"]): LeadDecisionChange {
    return { target_id: lead.id, status, consent: status === "EMAIL_APPROVED", media_consent: media.value.trim() || "Keine Medien" };
  }
  for (const [status, label] of options) {
    const item = document.createElement("label");
    const radio = document.createElement("input");
    radio.type = "radio";
    radio.name = `${prefix}-decision-${lead.id}`;
    radio.value = status;
    radio.checked = selected === status;
    radio.addEventListener("change", () => {
      if (radio.checked) changed(value(status));
    });
    radios.push(radio);
    item.append(radio, label);
    fieldset.append(item);
  }
  if (prefix === "desktop") {
    media.addEventListener("input", () => {
      if (radios.some((radio) => radio.checked && radio.value === "EMAIL_APPROVED")) changed(value("EMAIL_APPROVED"));
    });
  }
  const consent = document.createElement("p");
  consent.className = "lead-consent";
  consent.textContent =
    "„E-Mail zugestimmt“ dokumentiert die ausdrückliche Zustimmung zum Versand. Ohne Medienangabe werden keine Medien freigegeben.";
  if (prefix === "desktop") {
    const extra = document.createElement("details");
    const summary = document.createElement("summary");
    summary.textContent = "Medienfreigabe (optional)";
    extra.append(summary, mediaLabel);
    wrapper.append(fieldset, extra);
  } else wrapper.append(mediaLabel, fieldset, consent);
  return wrapper;
}
