import type { JobPlanningApi } from "./generated/apis/JobPlanningApi";
import type { JobRecord } from "./generated/models/JobRecord";
import { showError } from "../shared/elements";

export function reportSize(bytes: number): string {
  const units = ["B", "KiB", "MiB", "GiB"];
  const index = Math.min(units.length - 1, Math.max(0, Math.floor(Math.log(Math.max(1, bytes)) / Math.log(1024))));
  return `${(bytes / 1024 ** index).toLocaleString("de-DE", { maximumFractionDigits: index ? 2 : 0 })} ${units[index]}`;
}

export function reportStorage(job: JobRecord): HTMLElement {
  const label = document.createElement("span");
  label.textContent = reportSize(job.report_bytes + job.report_file_bytes);
  label.title = `Berichtsdateien: ${reportSize(job.report_file_bytes)} · DB-Archiv: ${reportSize(job.report_bytes)}. Ohne Website-Code und Git.`;
  if (job.reports_deleted) label.append(document.createTextNode(" · Detailberichte gelöscht"));
  return label;
}

export function deleteReports(api: JobPlanningApi, job: JobRecord, refresh: () => Promise<void>): HTMLElement {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "secondary";
  button.id = `job-delete-reports-${job.id}`;
  button.textContent = "Archivberichte löschen";
  button.disabled = job.report_bytes === 0 || job.reports_deleted || job.cleanup_pending;
  button.addEventListener("click", () => {
    if (!window.confirm("Detailberichte, Pläne und Befunde endgültig löschen? Nur Zeiten, Status und technischer Auftragsverlauf bleiben erhalten."))
      return;
    button.disabled = true;
    void api
      .deleteJobPlanningReports({ jobId: job.id })
      .then(refresh)
      .catch(showError)
      .finally(() => void refresh().catch(showError));
  });
  return button;
}
