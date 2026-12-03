import type { JobControlsApi } from "./generated/apis/JobControlsApi";
import type { JobRecord } from "./generated/models/JobRecord";
import { showError } from "../shared/elements";

export function jobControls(api: JobControlsApi, job: JobRecord, refresh: () => Promise<void>): HTMLElement {
  const controls = document.createElement("span");
  controls.className = "job-controls";
  function button(label: string, action: "pause" | "resume" | "cancel" | "cleanup", disabled = false): void {
    const button = document.createElement("button");
    button.type = "button";
    button.id = `job-${action}-${job.id}`;
    button.textContent = label;
    button.disabled = disabled;
    button.className = action === "resume" ? "job-play" : "secondary";
    if (action === "resume") button.setAttribute("aria-label", "Auftrag fortsetzen");
    button.addEventListener("click", () => {
      if (
        action === "cancel" &&
        !window.confirm(
          "Auftrag abbrechen und seine Arbeitsdaten sowie die zugehörige veröffentlichte Vorschau einschließlich älterer Versionen löschen?",
        )
      )
        return;
      if (action === "cleanup" && !window.confirm("Arbeitsdaten und zugehörige Vorschau bereinigen? Der Auftragsbericht bleibt erhalten.")) return;
      for (const control of controls.querySelectorAll("button")) control.disabled = true;
      const request = { jobId: job.id };
      const operation =
        action === "cleanup"
          ? api.cleanupJob(request)
          : action === "pause"
            ? api.pauseJob(request)
            : action === "resume"
              ? api.resumeJob(request)
              : api.cancelJob(request);
      void operation
        .then(refresh)
        .catch(showError)
        .finally(() => void refresh().catch(showError));
    });
    controls.append(button);
  }
  if (job.status === "RUNNING") button("Ⅱ Pause", "pause");
  if (job.status === "PENDING") button("▶", "resume", !job.paused);
  if (job.status === "RUNNING" || job.status === "PENDING") button("Abbrechen", "cancel");
  if (job.can_cleanup) button("Bereinigen", "cleanup");
  return controls;
}

export function jobCleanupStatus(job: JobRecord): HTMLElement {
  const status = document.createElement("span");
  status.textContent = job.data_cleaned === null ? "n. a." : job.data_cleaned ? "Ja" : "Nein";
  if (job.last_error === "MANUAL_CANCEL" && job.data_cleaned === false && !job.cleanup_pending)
    status.title = "Bereinigung fehlgeschlagen. Siehe technischen Verlauf.";
  if (job.cleanup_pending) {
    const spinner = document.createElement("span");
    spinner.className = "job-cleanup-spinner";
    spinner.setAttribute("role", "status");
    spinner.setAttribute("aria-label", "Datenbereinigung läuft");
    status.append(document.createTextNode(" "), spinner);
  }
  return status;
}
