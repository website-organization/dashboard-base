import type { JobControlsApi } from "./generated/apis/JobControlsApi";
import type { JobRecord } from "./generated/models/JobRecord";
import { showError } from "../shared/elements";

export function deleteGenerationJob(api: JobControlsApi, job: JobRecord, refresh: () => Promise<void>): HTMLElement {
  const controls = document.createElement("span");
  if (!job.can_delete && !job.deletion_pending) return controls;
  const button = document.createElement("button");
  button.type = "button";
  button.id = `job-delete-${job.id}`;
  button.className = "secondary";
  button.textContent = job.deletion_pending ? "Wird vollständig gelöscht …" : "Auftrag löschen";
  button.disabled = job.deletion_pending;
  button.addEventListener("click", () => {
    if (
      !window.confirm(
        `Website-Auftrag #${job.id} vollständig löschen und den Dateistand vor diesem Auftrag wiederherstellen? ` +
          "Zugehörige Vorschau, Datenbankeinträge, Berichte und Auftragsverlauf werden entfernt. Der Kunde bleibt erhalten. " +
          "Diese Löschung lässt sich nicht rückgängig machen.",
      )
    )
      return;
    button.disabled = true;
    button.textContent = "Löschung wird angefordert …";
    void api
      .deleteGenerationJob({ jobId: job.id })
      .then(refresh)
      .catch(showError)
      .finally(() => void refresh().catch(showError));
  });
  controls.append(button);
  return controls;
}
