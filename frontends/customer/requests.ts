import type { PortalRequestRecord } from "../admin/generated/models/PortalRequestRecord";
import { germanDate, node, requestKey, setText } from "./dom";

const labels: Record<PortalRequestRecord["status"], string> = {
  PENDING: "Auftrag eingegangen",
  BUILDING: "Wird umgesetzt",
  PUSHED: "Änderung bereitgestellt",
  WAITING_REPLY: "Ihre Antwort wird benötigt",
  ANSWERED: "Antwort erhalten",
  UNCHANGED: "Keine Änderung erforderlich",
  FAILED: "Prüfung nötig",
};

export function renderRequests(records: PortalRequestRecord[], csrf: string, canReply: boolean): void {
  const list = node("#portal-requests");
  const template = node<HTMLTemplateElement>("#portal-entry");
  node("#portal-empty").hidden = records.length > 0;
  for (const entry of list.querySelectorAll<HTMLElement>("[data-entry]")) {
    if (!records.some((record) => String(record.id) === entry.dataset.entry)) entry.remove();
  }
  for (const record of [...records].reverse()) {
    let article = list.querySelector<HTMLElement>(`[data-entry="${record.id}"]`);
    if (!article) {
      article = (template.content.firstElementChild as HTMLElement).cloneNode(true) as HTMLElement;
      article.dataset.entry = String(record.id);
      node<HTMLInputElement>('[name="request_key"]', article).value = requestKey();
      list.append(article);
    }
    const timestamp = node<HTMLTimeElement>("time", article);
    timestamp.dateTime = record.created_at;
    setText(timestamp, germanDate(record.created_at));
    setText(node("[data-entry-prompt]", article), record.prompt);
    setText(node("[data-entry-status]", article), labels[record.status]);
    article.dataset.status = record.status;
    const uploads = node("[data-entry-uploads]", article);
    const fingerprint = JSON.stringify(record.uploads);
    if (uploads.dataset.fingerprint !== fingerprint) {
      uploads.replaceChildren();
      uploads.dataset.fingerprint = fingerprint;
      for (const upload of record.uploads) {
        const item = document.createElement("li");
        const link = document.createElement("a");
        link.href = upload.url;
        link.textContent = upload.name;
        item.append(link);
        uploads.append(item);
      }
    }
    const question = node("[data-entry-question]", article);
    question.hidden = !record.question;
    setText(node("[data-question-text]", article), record.question ?? "");
    const form = node<HTMLFormElement>("form", article);
    form.hidden = record.status !== "WAITING_REPLY";
    form.dataset.blocked = String(!canReply);
    const button = node<HTMLButtonElement>('button[type="submit"]', form);
    button.disabled = !canReply || button.dataset.busy === "true";
    node<HTMLInputElement>('[name="csrf_token"]', form).value = csrf;
    node<HTMLInputElement>('[name="reply_to"]', form).value = String(record.id);
  }
}
