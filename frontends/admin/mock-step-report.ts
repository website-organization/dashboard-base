import type { E2EPhaseRecord } from "./generated/models/E2EPhaseRecord";
import { jobDate, jobDuration } from "./job-format";
import "./mock-step-report.css";

const states: Record<string, string> = {
  NOT_RUN: "○ Nicht ausgeführt",
  NOT_RECORDED: "○ Nicht aufgezeichnet",
  RUNNING: "◷ Läuft",
  WAITING: "◷ Wartet",
  RETRYING: "! Wiederholung nach Bereinigungsfehler",
  PASSED: "✓ Bestanden",
  FAILED: "✕ Fehlgeschlagen",
  CANCELLED: "○ Abgebrochen",
};

export function mockStepReport(steps: readonly E2EPhaseRecord[], prefix: string): HTMLOListElement {
  const list = document.createElement("ol");
  list.className = "mock-step-list";
  for (const step of steps) {
    const item = document.createElement("li");
    item.dataset.state = step.status;
    const label = document.createElement("p");
    const mode = step.mode === "MOCKED" ? "Gemockt" : step.mode === "PARTIAL_MOCK" ? "Teilweise gemockt" : "Echt";
    const elapsed = step.started_at && !step.completed_at ? ` · seit ${jobDuration(step.started_at, new Date().toISOString())}` : "";
    const duration = step.completed_at ? ` · ${step.duration_ms === null ? "Dauer unbekannt" : `${step.duration_ms} ms`}` : elapsed;
    label.textContent = `${states[step.status] ?? "○ Unbekannt"} · ${step.name} · ${mode}${duration}`;
    item.append(label);
    if (step.started_at || step.error || step.wait_reason || step.last_error) {
      const details = document.createElement("details");
      details.dataset.mockStep = `${prefix}-${step.id}`;
      const summary = document.createElement("summary");
      summary.textContent = step.error ? "Fehlerdetails" : "Zeit- und Ausführungsnachweis";
      const evidence = document.createElement("p");
      evidence.textContent = [
        step.started_at ? `Gestartet: ${jobDate(step.started_at)}` : "Start nicht aufgezeichnet",
        step.completed_at ? `Beendet: ${jobDate(step.completed_at)}` : "Noch nicht beendet",
        `Prüfaufrufe: ${step.attempts}`,
        `Bereinigungsfehler: ${step.retry_count}`,
        step.wait_reason ? `Wartegrund: ${step.wait_reason}` : "",
        step.error ? `Fehler: ${step.error}` : "",
        step.last_error ? `Zuletzt aufgetretener Fehler: ${step.last_error}` : "",
        step.timing_error ? "Systemuhr zurückgestellt; keine Dauer erfunden" : "",
      ]
        .filter(Boolean)
        .join(" · ");
      details.append(summary, evidence);
      item.append(details);
    }
    list.append(item);
  }
  return list;
}
