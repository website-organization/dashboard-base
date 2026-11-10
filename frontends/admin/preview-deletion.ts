import type { PreviewDeletionApi } from "./generated/apis/PreviewDeletionApi";
import type { WebsiteRecord } from "./generated/models/WebsiteRecord";

export function previewDeletion(client: PreviewDeletionApi, site: WebsiteRecord, changed: () => Promise<void>): HTMLElement {
  const container = document.createElement("div");
  if (!site.preview_url || site.preview_commit === null || site.preview_sequence === null) return container;
  const title = document.createElement("h3");
  title.textContent = "Demo löschen";
  const impact = document.createElement("p");
  impact.textContent = site.source_preserved_on_delete
    ? "Entfernt die Vorschau. Produktive Veröffentlichung und Quellcode bleiben erhalten."
    : "Entfernt die Vorschau und den vollständigen Website-Ordner aus dem Repository.";
  const form = document.createElement("form");
  const label = document.createElement("label");
  const confirmed = document.createElement("input");
  confirmed.type = "checkbox";
  confirmed.required = true;
  label.append(confirmed, document.createTextNode(" Diese Vorschau löschen"));
  const button = document.createElement("button");
  button.type = "submit";
  button.textContent = "Demo löschen";
  const notice = document.createElement("p");
  notice.setAttribute("role", "status");
  const pending = site.preview_delete_status === "PENDING" || site.preview_delete_status === "RUNNING";
  button.disabled = confirmed.disabled = pending;
  if (pending) notice.textContent = `Vorschau wird entfernt · Auftrag ${site.preview_delete_job_id ?? ""}`;
  form.append(label, button, notice);
  container.append(title, impact, form);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (button.disabled || !confirmed.checked || site.preview_commit === null || site.preview_sequence === null) return;
    button.disabled = true;
    button.setAttribute("aria-busy", "true");
    notice.textContent = "Löschung wird beauftragt …";
    void client
      .deleteWebsitePreview({
        slug: site.slug,
        deleteWebsitePreviewRequest: { commit: site.preview_commit, sequence: site.preview_sequence, confirmed: true },
      })
      .then(async (job) => {
        notice.textContent = `Vorschau wird entfernt · Auftrag ${job.id}`;
        confirmed.disabled = true;
        try {
          await changed();
        } catch {
          notice.textContent += " · Übersicht konnte nicht aktualisiert werden. Bitte neu laden.";
        }
      })
      .catch((error: unknown) => {
        notice.textContent = error instanceof Error ? error.message : "Löschung konnte nicht beauftragt werden.";
        button.disabled = false;
      })
      .finally(() => button.removeAttribute("aria-busy"));
  });
  return container;
}
