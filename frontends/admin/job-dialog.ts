import { liveView } from "../shared/live-view";
import { ApiError } from "./generated/runtime";
import type { JobPlanningApi } from "./generated/apis/JobPlanningApi";
import type { JobControlsApi } from "./generated/apis/JobControlsApi";
import type { JobsApi } from "./generated/apis/JobsApi";
import type { AdminCustomersApi } from "./generated/apis/AdminCustomersApi";
import type { TargetsApi } from "./generated/apis/TargetsApi";
import { actionLink } from "./action-link";
import { reportSize } from "./job-report-storage";
import { jobControls } from "./job-controls";
import { jobLinks } from "./job-links";
import { jobActivityPanel } from "./job-activity-panel";
import { jobAcceptanceReport } from "./job-acceptance-report";
import { jobOriginals } from "./job-originals";
import { jobRowTiming } from "./job-row-timing";
import { jobBadge, jobDate } from "./job-format";
import { objectDialog } from "./object-dialog";
import { objectFields } from "./object-fields";

export interface JobClients {
  jobs: JobsApi;
  controls: JobControlsApi;
  planning: JobPlanningApi;
  customers: AdminCustomersApi;
  targets: TargetsApi;
  website: (slug: string) => Promise<void>;
}

export function jobDialog(clients: JobClients, identifier: number, changed: () => Promise<void>): () => Promise<void> {
  const body = document.createElement("div");
  body.className = "job-detail";
  body.innerHTML = `<p data-job-time=""></p><div data-job-summary=""><p role="status">Details werden geladen …</p></div>
<div data-job-inspection=""></div>
<div data-job-activity=""></div><div data-job-actions=""></div>`;
  const inspection = jobAcceptanceReport(clients.jobs, identifier, () => jobOriginals(clients.jobs, identifier), clients.planning, clients.controls);
  const activity = jobActivityPanel(clients.jobs, identifier);
  body.querySelector("[data-job-inspection]")?.append(inspection.element);
  body.querySelector("[data-job-activity]")?.append(activity.element);
  const dialog = objectDialog(`Auftrag #${identifier}`, body);
  dialog.addEventListener("close", () => document.getElementById(`job-details-${identifier}`)?.focus());
  let previous = "";
  let busy = false;
  let revision = 0;
  let pending: Promise<void> | undefined;
  function refresh(): Promise<void> {
    if (!dialog.isConnected || !dialog.open || busy) return Promise.resolve();
    pending ??= load().finally(() => {
      pending = undefined;
    });
    return pending;
  }
  async function load(): Promise<void> {
    if (!dialog.isConnected || !dialog.open || busy) return;
    const requested = ++revision;
    const details = await clients.jobs.getJobDetails({ jobId: identifier, compact: true }).catch(async (error: unknown) => {
      if (!(error instanceof ApiError) || error.status !== 404) throw error;
      dialog.close();
      await changed();
      return undefined;
    });
    if (!details) return;
    if (!dialog.isConnected || !dialog.open || busy || requested !== revision) return;
    const timing = body.querySelector<HTMLElement>("[data-job-time]");
    if (timing) jobRowTiming(clients.jobs, details.job, timing);
    const serialized = JSON.stringify(details);
    if (previous === serialized) return;
    previous = serialized;
    const scroll = dialog.scrollTop;
    const focused = document.activeElement?.id;
    const summary = body.querySelector("[data-job-summary]");
    const job = details.job;
    const links = jobLinks(clients, job);
    summary?.replaceChildren(
      jobBadge(job),
      objectFields([
        ["Auftrag", `${job.label} · #${job.id}`],
        ["Aktueller Schritt", job.step],
        ["Ursache", job.reason],
        ["Erfasst", jobDate(job.created_at)],
        ["Gestartet", jobDate(job.started_at)],
        ["Beendet", jobDate(job.finished_at)],
        ["Nächste Ausführung", job.status === "PENDING" ? jobDate(job.available_at) : "—"],
        ["Technischer Fehler", job.last_error],
        ["Berichtsspeicher", reportSize(job.report_bytes + job.report_file_bytes)],
        ["Davon Berichtsdateien", reportSize(job.report_file_bytes)],
        ["Davon DB-Archiv", reportSize(job.report_bytes)],
      ]),
      links,
    );
    inspection.update(details.acceptance_summary, details.job.data_cleaned === true, details.job.reports_deleted);
    activity.update("Technischer Verlauf", `${job.available_at}:${job.status}:${job.finished_at ?? ""}:${job.attempts}`);
    const actions = body.querySelector("[data-job-actions]");
    actions?.replaceChildren(
      jobControls(clients.controls, job, async () => {
        await changed();
        await refresh();
      }),
    );
    if (job.can_retry) {
      const retry = actionLink("Erneut starten", async () => {
        busy = true;
        try {
          await clients.jobs.retryJob({ jobId: identifier });
        } finally {
          busy = false;
        }
        await changed();
        await refresh();
      });
      retry.id = "job-detail-retry";
      actions?.append(retry);
    } else if (job.status === "FAILED") {
      const reason = document.createElement("p");
      reason.textContent = job.retry_blocked_reason;
      actions?.append(reason);
    }
    dialog.scrollTop = scroll;
    if (focused) document.getElementById(focused)?.focus({ preventScroll: true });
  }
  liveView({
    element: dialog,
    tables: ["jobs", "job_logs", "job_reports", "job_attempts", "website_builds", "mock_runs", "mock_run_sites", "mock_browser_tasks"],
    refresh,
  });
  return refresh;
}
