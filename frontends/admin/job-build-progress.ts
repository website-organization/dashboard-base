import type { JobBuildProgress } from "./generated/models/JobBuildProgress";
import type { JobBuildStep } from "./generated/models/JobBuildStep";
import { jobDate } from "./job-format";

const labels: Record<JobBuildStep["status"], string> = {
  PENDING: "Ausstehend",
  RUNNING: "Läuft",
  PASSED: "Erfolgreich",
  FAILED: "Fehlgeschlagen",
  BLOCKED: "Blockiert",
};

export function jobBuildProgress(progress: JobBuildProgress | undefined): HTMLElement {
  const section = document.createElement("section");
  section.className = "job-build-progress";
  section.hidden = !progress?.steps.length;
  if (!progress?.steps.length) return section;
  const heading = document.createElement("h3");
  heading.textContent = "Alle Teilschritte der Website-Erstellung";
  section.append(heading);
  if (!progress.has_recorded_history) {
    const note = document.createElement("p");
    note.textContent = "Für diesen Auftrag wurden noch keine detaillierten Schrittzeiten gespeichert. Ungeprüfte Schritte bleiben ausstehend.";
    section.append(note);
  }
  const list = document.createElement("ol");
  for (const step of progress.steps) {
    const item = document.createElement("li");
    item.dataset.step = step.id;
    item.dataset.status = step.status;
    const title = document.createElement("strong");
    title.textContent = step.label;
    const status = document.createElement("span");
    status.className = "job-build-status";
    status.textContent = labels[step.status];
    item.append(title, status);
    if (step.completed !== null && step.count_label && (step.completed > 0 || step.total !== null || step.status === "RUNNING")) {
      const count = document.createElement("p");
      count.textContent = `${step.completed}${step.total === null ? "" : `/${step.total}`} ${step.count_label}`;
      item.append(count);
      if (step.total !== null && step.total > 0) {
        const meter = document.createElement("progress");
        meter.max = step.total;
        meter.value = Math.min(step.completed, step.total);
        meter.setAttribute("aria-label", step.count_label);
        item.append(meter);
      }
    }
    if (step.reason) {
      const reason = document.createElement("p");
      reason.className = "job-build-reason";
      reason.textContent = step.reason;
      item.append(reason);
    }
    if (step.updated_at) {
      const timing = document.createElement("details");
      const summary = document.createElement("summary");
      summary.textContent = "Zeiten und Versuche";
      const values = document.createElement("p");
      values.textContent =
        `Beginn: ${jobDate(step.started_at)} · Letzte Aktivität: ${jobDate(step.updated_at)} · ` +
        `Ende: ${jobDate(step.finished_at)} · Versuche: ${step.attempts}`;
      timing.append(summary, values);
      item.append(timing);
    }
    list.append(item);
  }
  section.append(list);
  return section;
}
