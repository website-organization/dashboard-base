import type { JobsApi } from "./generated/apis/JobsApi";
import "./original-evidence.css";
import { liveView, unchanged } from "../shared/live-view";
import { showError } from "../shared/elements";
import { actionLink } from "./action-link";
import { objectDialog } from "./object-dialog";
import { originalPageDialog } from "./original-page-dialog";

export async function jobOriginals(api: JobsApi, jobId: number): Promise<void> {
  const body = document.createElement("div");
  body.className = "original-evidence";
  const status = document.createElement("p");
  status.setAttribute("role", "status");
  const note = document.createElement("p");
  note.textContent =
    "Die Ansichten zeigen gesicherte Originaldateien. Sitzungsabhängige Funktionen und Bedienzustände benötigen zusätzliche Nachweise.";
  const list = document.createElement("ol");
  const navigation = document.createElement("div");
  const current = document.createElement("span");
  let page = 1;
  let total = 0;
  let revision = 0;
  let busy = false;
  const previous = document.createElement("button");
  const next = document.createElement("button");
  for (const [button, label, offset] of [
    [previous, "Vorherige", -1],
    [next, "Nächste", 1],
  ] as const) {
    button.type = "button";
    button.textContent = label;
    button.addEventListener("click", () => {
      if (busy || (offset === -1 ? page === 1 : page * 10 >= total)) return;
      busy = true;
      page += offset;
      updateNavigation();
      void refresh()
        .catch(showError)
        .finally(() => {
          busy = false;
          updateNavigation();
        });
    });
  }
  function updateNavigation(): void {
    previous.disabled = busy || page === 1;
    next.disabled = busy || page * 10 >= total;
  }
  navigation.append(previous, current, next);
  body.append(status, note, list, navigation);
  const dialog = objectDialog(`Originalbestand · Auftrag #${jobId}`, body);
  async function refresh(): Promise<void> {
    const requested = ++revision;
    const result = await api.listJobOriginals({ jobId, page, pageSize: 10 });
    if (!dialog.isConnected || requested !== revision) return;
    total = result.total;
    if (page > 1 && (page - 1) * 10 >= total) {
      page = Math.max(1, Math.ceil(total / 10));
      await refresh();
      return;
    }
    status.textContent = `${result.captured_pages} von ${total} Originalseiten auf Desktop und Mobil erfasst.`;
    if (!total) status.textContent = "Für diesen Auftrag wurde noch kein Originalbestand gesichert.";
    if (total && !result.captured_pages) status.textContent += " Es liegen noch keine gespeicherten Browseransichten vor.";
    updateNavigation();
    current.textContent = ` Seite ${page} von ${Math.max(1, Math.ceil(total / 10))} `;
    if (!unchanged(list, result.items)) return;
    list.replaceChildren();
    list.start = (page - 1) * 10 + 1;
    for (const item of result.items) {
      const entry = document.createElement("li");
      const title = item.title || item.url;
      const open = actionLink(title, () => originalPageDialog(api, jobId, item.index, title));
      open.disabled = !item.captured;
      const details = document.createElement("p");
      const state = item.captured ? `${item.finding_count} Befunde` : "Erfassung ausstehend";
      details.textContent = `${item.language || "Sprache nicht angegeben"} · ${item.url} · ${state}`;
      entry.append(open, details);
      list.append(entry);
    }
  }
  liveView({ element: dialog, tables: ["website_builds"], refresh });
  await refresh();
}
