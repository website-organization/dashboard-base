import type { JobsApi } from "./generated/apis/JobsApi";
import { cell, element, onAction, showError } from "../shared/elements";
import { actionLink } from "./action-link";
import { jobCleanupStatus, jobControls } from "./job-controls";
import { deleteGenerationJob } from "./job-deletion";
import { deleteReports, reportStorage } from "./job-report-storage";
import { jobLinks } from "./job-links";
import type { JobClients } from "./job-dialog";
import { jobDeepLink } from "./job-deep-link";
import { jobRowTiming } from "./job-row-timing";
import { jobBadge, jobDate } from "./job-format";
import { jobPanels, jobViews } from "./job-layout";
import { sectionNavigation } from "./section-navigation";
import { savedState, saveState, tablePageSize, tableState } from "./table-state";

export function jobTable(clients: JobClients): () => Promise<void> {
  const dialogs = jobDeepLink(clients, refresh);
  const saved = tableState("jobs", ["#job-size"]);
  element<HTMLInputElement>("#job-search").value = "";
  element<HTMLSelectElement>("#job-result").value = "ALL";
  element<HTMLInputElement>("#job-system").checked = savedState("jobs-system").enabled === true;
  let page = 1;
  let total = 0;
  let revision = 0;
  let lastRows = "";
  let initializing = true;
  let view: keyof typeof jobViews = "RUNNING";
  async function refresh(): Promise<void> {
    const requested = ++revision;
    const result = element<HTMLSelectElement>("#job-result").value;
    const parameters: NonNullable<Parameters<JobsApi["listJobs"]>[0]> = {
      view,
      page,
      pageSize: tablePageSize("#job-size"),
      search: element<HTMLInputElement>("#job-search").value,
      includeSystem: element<HTMLInputElement>("#job-system").checked,
      result: result === "DONE" || result === "COMPLETED" || result === "FAILED" || result === "CANCELLED" ? result : "ALL",
    };
    const response = await clients.jobs.listJobs(parameters);
    if (requested !== revision) return;
    total = response.total;
    const size = tablePageSize("#job-size");
    if (page > 1 && (page - 1) * size >= total) {
      page = Math.max(1, Math.ceil(total / size));
      await refresh();
      return;
    }
    for (const id of Object.keys(jobViews) as (keyof typeof jobViews)[]) {
      element(`#jobs-tab-${id}`).textContent = `${jobViews[id]} (${response.counts[id]})`;
    }
    const body = element<HTMLTableSectionElement>("#jobs");
    const focused = document.activeElement?.id;
    const serialized = JSON.stringify(response.items);
    if (serialized !== lastRows) {
      lastRows = serialized;
      body.replaceChildren();
      for (const job of response.items) {
        const row = body.insertRow();
        const title = cell(row, `${job.label} · #${job.id}`);
        title.append(jobBadge(job));
        const identity = row.insertCell();
        identity.append(jobLinks(clients, job));
        const step = cell(row, job.step);
        if (job.reason) {
          const reason = document.createElement("p");
          reason.textContent = job.reason;
          step.append(reason);
        }
        const timing = row.insertCell();
        jobRowTiming(clients.jobs, job, timing);
        if (job.status === "PENDING") {
          const next = document.createElement("p");
          next.textContent = job.paused ? "Automatische Verarbeitung pausiert" : `Nächste Ausführung: ${jobDate(job.available_at)}`;
          timing.append(next);
        }
        const details = actionLink("Details", () => dialogs.open(job.id));
        details.id = `job-details-${job.id}`;
        const labels = ["Auftrag", "Kunde / Website", "Aktueller Schritt", "Zeitpunkt"];
        if (view === "WAITING") {
          cell(row, job.paused ? "Ja" : "Nein");
          labels.push("Pausiert?");
        }
        if (view === "HISTORY") {
          row.insertCell().append(jobCleanupStatus(job));
          row.insertCell().append(reportStorage(job));
          labels.push("Daten bereinigt?", "Berichtsspeicher");
        }
        const actions = row.insertCell();
        actions.append(details, jobControls(clients.controls, job, refresh));
        if (view === "HISTORY") actions.append(deleteReports(clients.planning, job, refresh), deleteGenerationJob(clients.controls, job, refresh));
        labels.push("Aktionen");
        Array.from(row.cells).forEach((column, index) => (column.dataset.label = labels[index]));
      }
    } else {
      for (const job of response.items) {
        const timing = document.getElementById(`job-details-${job.id}`)?.closest("tr")?.cells[3];
        if (timing) jobRowTiming(clients.jobs, job, timing);
      }
    }
    element("#job-empty").hidden = total !== 0;
    element("#job-page").textContent = `Seite ${page} von ${Math.max(1, Math.ceil(total / size))} · ${total} Treffer`;
    element<HTMLButtonElement>("#job-previous").disabled = page === 1;
    element<HTMLButtonElement>("#job-next").disabled = page * size >= total;
    element("#job-updated").textContent = `Aktualisiert: ${jobDate(response.observed_at)} · Zähler ohne Ergebnisfilter`;
    saved.save(page);
    if (focused) document.getElementById(focused)?.focus({ preventScroll: true });
    await dialogs.refresh();
  }
  sectionNavigation("jobs", jobPanels, (id) => {
    const selected = (Object.keys(jobViews) as (keyof typeof jobViews)[]).find((value) => value === id);
    if (!selected) return;
    view = selected;
    lastRows = "";
    const labels = ["Auftrag", "Kunde / Website", "Aktueller Schritt", "Zeitpunkt"];
    if (view === "WAITING") labels.push("Pausiert?");
    if (view === "HISTORY") labels.push("Daten bereinigt?", "Berichtsspeicher");
    labels.push("Aktionen");
    element("#jobs-head").replaceChildren(
      ...labels.map((label) => {
        const heading = document.createElement("th");
        heading.scope = "col";
        heading.textContent = label;
        return heading;
      }),
    );
    element(`#jobs-panel-${id}`).append(element("#job-list"));
    element("#job-result-field").hidden = view !== "HISTORY";
    if (!initializing) {
      page = 1;
      void refresh().catch(showError);
    }
  });
  initializing = false;
  onAction("#job-filters", async () => {
    page = 1;
    saveState("jobs-system", { enabled: element<HTMLInputElement>("#job-system").checked });
    await refresh();
  });
  onAction("#refresh-jobs", refresh);
  onAction("#job-previous", async () => {
    if (page > 1) page--;
    await refresh();
  });
  onAction("#job-next", async () => {
    if (page * tablePageSize("#job-size") < total) page++;
    await refresh();
  });
  return refresh;
}
