import type { JobPhasePage } from "./generated/models/JobPhasePage";
import { jobPhasePageDetail } from "./job-phase-page-detail";
import { registerPanelLoader } from "./job-panel-loading";
import { replacePanelContent } from "./job-panel-retention";
import { registerWorkPage } from "./job-work-page-retention";

export function jobWorkPage(
  page: JobPhasePage,
  index: number,
  status: string,
  label: string,
  loadPage?: (key: string) => Promise<JobPhasePage>,
): HTMLDetailsElement {
  const details = document.createElement("details");
  details.className = "job-work-page";
  details.dataset.panelKey = `work-page-${index}-${page.original_url ?? page.path ?? page.key}`;
  details.dataset.status = status;
  const title = document.createElement("summary");
  title.textContent = `${page.label} · ${label}`;
  const body = document.createElement("div");
  details.append(title, body);
  let version = 0;
  let loaded = -1;
  let pending: Promise<void> | undefined;
  const loading = document.createElement("p");
  loading.setAttribute("role", "status");
  const state: Parameters<typeof registerWorkPage>[1] = {
    page,
    status,
    label,
    loadPage,
    update(next): void {
      state.page = next.page;
      state.status = next.status;
      state.label = next.label;
      state.loadPage = next.loadPage;
      version++;
      details.dataset.status = next.status;
      title.textContent = `${next.page.label} · ${next.label}`;
      if (details.open && details.isConnected) void load().catch(() => undefined);
    },
  };
  async function render(requested: number): Promise<void> {
    if (!body.childNodes.length) {
      loading.textContent = "Unterseitendetails werden geladen …";
      body.append(loading);
    }
    try {
      const current = state.loadPage ? await state.loadPage(state.page.key) : state.page;
      if (!details.isConnected) throw new Error("Die Phasenansicht wurde inzwischen aktualisiert.");
      replacePanelContent(body, jobPhasePageDetail(current, index), false);
      loaded = requested;
    } catch (error) {
      if (requested === version) {
        loading.textContent = "Unterseitendetails konnten nicht geladen werden. Zum erneuten Laden schließen und öffnen.";
        body.append(loading);
      }
      throw error;
    }
  }
  function load(): Promise<void> {
    if (!details.open || loaded === version) return Promise.resolve();
    if (!pending) {
      const requested = version;
      pending = render(requested).finally(() => {
        pending = undefined;
        if (requested !== version && details.open && details.isConnected) void load().catch(() => undefined);
      });
    }
    return pending;
  }
  registerWorkPage(details, state);
  registerPanelLoader(details, load);
  details.addEventListener("toggle", () => void load().catch(() => undefined));
  return details;
}
