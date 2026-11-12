import type { E2ERunSummary } from "./generated/models/E2ERunSummary";

export function e2eProgress(run: E2ERunSummary): HTMLElement {
  const section = document.createElement("div");
  if (!run.progress) return section;
  const text = document.createElement("p");
  text.textContent = `${run.progress.phase} · ${run.progress.completed} von ${run.progress.total} Schritten abgeschlossen`;
  const progress = document.createElement("progress");
  progress.max = run.progress.total;
  progress.value = run.progress.completed;
  progress.setAttribute("aria-label", "Tatsächlich abgeschlossene Schritte des laufenden Tests");
  section.append(text, progress);
  return section;
}
