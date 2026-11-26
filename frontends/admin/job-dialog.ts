import { liveView } from "../shared/live-view";
import type { JobsApi } from "./generated/apis/JobsApi";
import type { AdminCustomersApi } from "./generated/apis/AdminCustomersApi";
import type { TargetsApi } from "./generated/apis/TargetsApi";
import { actionLink } from "./action-link";
import { jobLinks } from "./job-links";
import { jobAttempts } from "./job-attempts";
import { jobBuildProgress } from "./job-build-progress";
import { jobAcceptanceReport } from "./job-acceptance-report";
import { jobOriginals } from "./job-originals";
import { jobBadge, jobDate, jobTiming } from "./job-format";
import { objectDialog } from "./object-dialog";
import { objectFields } from "./object-fields";

export interface JobClients {
  jobs: JobsApi;
  customers: AdminCustomersApi;
  targets: TargetsApi;
  website: (slug: string) => Promise<void>;
}

export function jobDialog(
  clients: JobClients,
  identifier: number,
  changed: () => Promise<void>,
  open: (id: number) => Promise<void>,
): () => Promise<void> {
  const body = document.createElement("div");
  body.className = "job-detail";
  body.innerHTML = `<p data-job-time=""></p><div data-job-summary=""></div><div data-job-build=""></div><h3>Verbundene Verarbeitungsschritte</h3>
<p>Nur über denselben Build oder dieselbe Rechnung ausdrücklich verbundene Aufträge werden zusammen gezeigt.</p>
<ol data-job-workflow=""></ol><h3>Alle Ausführungsversuche</h3><div data-job-attempts=""></div>
<details><summary>Technisches Protokoll</summary><pre data-job-logs=""></pre></details><div data-job-actions=""></div>`;
  const dialog = objectDialog(`Auftrag #${identifier}`, body);
  dialog.addEventListener("close", () => document.getElementById(`job-details-${identifier}`)?.focus());
  let previous = "";
  let busy = false;
  let revision = 0;
  async function refresh(): Promise<void> {
    if (!dialog.isConnected || busy) return;
    const requested = ++revision;
    const details = await clients.jobs.getJobDetails({ jobId: identifier });
    if (!dialog.isConnected || busy || requested !== revision) return;
    const timing = body.querySelector<HTMLElement>("[data-job-time]");
    if (timing) timing.textContent = jobTiming(details.job);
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
      ]),
      links,
    );
    const workflow = body.querySelector("[data-job-workflow]");
    workflow?.replaceChildren();
    for (const step of details.workflow) {
      const item = document.createElement("li");
      const link = actionLink(`${step.label} · #${step.id}`, async () => {
        dialog.close();
        await open(step.id);
      });
      item.append(link, document.createTextNode(` · ${step.status_label} · ${step.step}`));
      workflow?.append(item);
    }
    body.querySelector("[data-job-attempts]")?.replaceChildren(jobAttempts(details.attempts));
    body.querySelector("[data-job-build]")?.replaceChildren(jobBuildProgress(details.build_progress));
    body.querySelector("[data-job-build]")?.append(jobAcceptanceReport(details.acceptance_report));
    if (details.build_progress.steps.length)
      body.querySelector("[data-job-build]")?.append(actionLink("Originalbestand und Befunde", () => jobOriginals(clients.jobs, identifier)));
    const logs = body.querySelector("[data-job-logs]");
    if (logs)
      logs.textContent = details.logs.map((entry) => `${jobDate(entry.created_at)}  ${entry.event}`).join("\n") || "Noch keine Protokolleinträge.";
    const actions = body.querySelector("[data-job-actions]");
    actions?.replaceChildren();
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
    tables: ["jobs", "job_logs", "job_attempts", "website_builds", "mock_runs", "mock_run_sites", "mock_browser_tasks"],
    refresh,
  });
  return refresh;
}
