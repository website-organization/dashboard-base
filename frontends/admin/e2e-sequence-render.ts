import type { E2ESequence } from "./generated/models/E2ESequence";
import { e2eName } from "./e2e-history-render";
import { e2eAction } from "./e2e-catalog-render";
import { e2eProgress } from "./e2e-progress";

export function e2eSequenceStatus(status: E2ESequence["status"]): string {
  return {
    QUEUED: "○ Eingeplant",
    RUNNING: "◷ Läuft",
    WAITING: "◷ Wartet",
    CLEANING: "◷ Wird bereinigt",
    CANCELLING: "◷ Wird beendet und bereinigt",
    PASSED: "✓ Bestanden",
    FAILED: "✕ Fehlgeschlagen",
    CANCELLED: "○ Abgebrochen",
  }[status];
}

export function e2eSequenceCard(sequence: E2ESequence, open: (id: string) => void, cancel: (id: number) => void, expanded: boolean): HTMLElement {
  const section = document.createElement("section");
  section.className = "e2e-selection";
  const title = document.createElement("h3");
  const badge = document.createElement("span");
  badge.className = `e2e-status e2e-status-${sequence.status.toLowerCase()}`;
  badge.textContent = e2eSequenceStatus(sequence.status);
  title.append(`Auswahl ${sequence.id} · `, badge);
  const created = document.createElement("p");
  created.textContent = `Angefordert ${new Date(sequence.requested_at).toLocaleString("de-DE")}`;
  const count = document.createElement("p");
  const skipped = sequence.results.filter((result) => result.status === "SKIPPED").length;
  const finished = sequence.results.length - skipped;
  count.textContent = `${finished} von ${sequence.test_ids.length} Tests beendet${skipped ? ` · ${skipped} übersprungen` : ""}`;
  const progress = document.createElement("progress");
  progress.max = sequence.test_ids.length;
  progress.value = finished;
  progress.setAttribute("aria-label", `Auswahl ${sequence.id}: tatsächlich beendete Tests`);
  section.append(title, created, count, progress);
  if (sequence.wait_reason && ["WAITING", "QUEUED"].includes(sequence.status)) {
    const waiting = document.createElement("p");
    waiting.textContent =
      sequence.wait_reason === "E2E_RUNTIME_PENDING" ? "Wartet auf den laufenden Test und dessen Bereinigung." : sequence.wait_reason;
    section.append(waiting);
  }
  if (sequence.error) {
    const error = document.createElement("p");
    error.textContent = `Fehler: ${sequence.error}`;
    section.append(error);
  }
  const active = !["PASSED", "FAILED", "CANCELLED"].includes(sequence.status);
  if (sequence.current_run) {
    const run = sequence.current_run;
    const details = e2eAction(`${e2eName(run.scenario)}: Details`, `e2e-selection-current-${sequence.id}`, () => open(run.id));
    section.append(e2eProgress(run), details);
  }
  if (active) {
    const stop = e2eAction("Beenden & bereinigen", `e2e-selection-cancel-${sequence.id}`, () => cancel(sequence.id));
    stop.disabled = sequence.status === "CANCELLING";
    section.append(stop);
  }
  const details = document.createElement("details");
  details.dataset.sequenceId = String(sequence.id);
  details.open = expanded;
  const summary = document.createElement("summary");
  summary.textContent = "Auswahl und Einzelergebnisse";
  details.append(summary);
  const list = document.createElement("ol");
  for (const id of sequence.test_ids) {
    const result = sequence.results.find((item) => item.scenario === id);
    const item = document.createElement("li");
    const status = result?.status === "SKIPPED" ? "○ Übersprungen" : result ? e2eSequenceStatus(result.status) : "○ Noch nicht beendet";
    item.textContent = `${e2eName(id)} · ${status} `;
    const reference = result?.run_id;
    if (reference) item.append(e2eAction("Bericht öffnen", `e2e-selection-result-${sequence.id}-${id}`, () => open(reference)));
    list.append(item);
  }
  details.append(list);
  section.append(details);
  return section;
}
