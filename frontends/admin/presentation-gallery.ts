import type { JobsApi } from "./generated/apis/JobsApi";
import { liveView, unchanged } from "../shared/live-view";
import { showError } from "../shared/elements";

export function presentationGallery(api: JobsApi, dialog: HTMLDialogElement, jobId: number, pageIndex: number): HTMLElement {
  const details = document.createElement("details");
  const summary = document.createElement("summary");
  summary.textContent = "Gesicherte Aufnahmen der erzeugten Vorschau";
  const note = document.createElement("p");
  note.textContent =
    "Eine Aufnahme ist keine Freigabe. Auch fehlgeschlagene visuelle Prüfungen bleiben nachvollziehbar; maßgeblich ist der Auftragsstatus.";
  const status = document.createElement("p");
  status.setAttribute("role", "status");
  const gallery = document.createElement("div");
  gallery.className = "original-gallery";
  const previous = document.createElement("button");
  const next = document.createElement("button");
  const urls = new Set<string>();
  let page = 1;
  let total = 0;
  let busy = false;
  let revision = 0;
  const release = (): void => {
    urls.forEach((url) => URL.revokeObjectURL(url));
    urls.clear();
  };
  const navigation = (): void => {
    previous.disabled = busy || page === 1;
    next.disabled = busy || page * 10 >= total;
  };
  async function refresh(): Promise<void> {
    if (!details.open || !dialog.isConnected) return;
    const requested = ++revision;
    busy = true;
    navigation();
    try {
      const result = await api.listJobPresentations({ jobId, pageIndex, page, pageSize: 10 });
      if (!dialog.isConnected || requested !== revision) return;
      total = result.total;
      if (page > 1 && (page - 1) * 10 >= total) {
        page = Math.max(1, Math.ceil(total / 10));
        await refresh();
        return;
      }
      status.textContent = total ? `${total} Bildabschnitte · Seite ${page} von ${Math.ceil(total / 10)}` : "Noch keine Zielaufnahmen gespeichert.";
      if (unchanged(gallery, result.items)) return;
      release();
      gallery.replaceChildren();
      for (const item of result.items) {
        const figure = document.createElement("figure");
        const caption = document.createElement("figcaption");
        const state = item.current_version ? "Aktuelle Prüfversion" : "Frühere Prüfversion";
        caption.textContent = [
          `${item.path} · ${item.width}px · ab ${item.top}px`,
          `${state} ${item.sequence}`,
          new Date(item.created_at).toLocaleString("de-DE"),
        ].join(" · ");
        const open = document.createElement("button");
        open.type = "button";
        open.textContent = "Aufnahme laden";
        open.addEventListener("click", () => {
          open.disabled = true;
          void api
            .getJobPresentationImage({ jobId, pageIndex, captureSha256: item.capture_sha256 })
            .then(async (blob) => {
              if (!dialog.isConnected || !figure.isConnected) return;
              const url = URL.createObjectURL(blob);
              urls.add(url);
              const image = document.createElement("img");
              image.src = url;
              image.width = item.width;
              image.height = 1000;
              image.alt = `Gesicherte Vorschau ${item.path} · ${item.width}px · ab ${item.top}px`;
              const full = document.createElement("a");
              full.href = url;
              full.target = "_blank";
              full.rel = "noopener noreferrer";
              full.textContent = "Aufnahme in voller Größe öffnen";
              figure.prepend(image);
              open.replaceWith(full);
              await image.decode();
            })
            .catch((error: unknown) => {
              open.disabled = false;
              showError(error);
            });
        });
        figure.append(caption, open);
        gallery.append(figure);
      }
    } finally {
      busy = false;
      navigation();
    }
  }
  for (const [button, label, offset] of [
    [previous, "Vorherige Aufnahmen", -1],
    [next, "Weitere Aufnahmen", 1],
  ] as const) {
    button.type = "button";
    button.textContent = label;
    button.addEventListener("click", () => {
      if (busy || button.disabled) return;
      page += offset;
      void refresh().catch(showError);
    });
  }
  details.addEventListener("toggle", () => void refresh().catch(showError));
  dialog.addEventListener("close", release, { once: true });
  liveView({ element: dialog, tables: ["website_builds"], refresh });
  details.append(summary, note, status, gallery, previous, next);
  navigation();
  return details;
}
