import type { JobPlanningScope } from "./generated/models/JobPlanningScope";
import { planningTiming } from "./job-planning-time";

export const planningStatuses = {
  PENDING: "Offen",
  RUNNING: "In Bearbeitung",
  PLANNED: "Erstellt",
  FAILED: "Fehlgeschlagen",
  WAITING: "Wartet auf Abhängigkeiten",
  BLOCKED: "Klärung erforderlich",
  PAUSED: "Pausiert",
  INTERRUPTED: "Unterbrochen",
};

function paragraph(parent: HTMLElement, text: string): void {
  const item = document.createElement("p");
  item.textContent = text;
  parent.append(item);
}

export function planningScope(
  scope: JobPlanningScope,
  plan: (scope: JobPlanningScope) => HTMLElement,
  kind: "rebuild" | "test" = "rebuild",
): HTMLDetailsElement {
  const details = document.createElement("details");
  details.dataset.panelKey = `${kind}-planning-${scope.key}`;
  details.dataset.status = scope.status;
  const title = document.createElement("summary");
  title.textContent = `${scope.label} · ${planningStatuses[scope.status]}${scope.reused ? " · Wiederverwendet" : ""}`;
  details.append(title);
  let rendered = false;
  details.addEventListener("toggle", () => {
    if (!details.open || rendered) return;
    rendered = true;
    const content = document.createElement("div");
    if (scope.source_url && /^https?:\/\//i.test(scope.source_url)) {
      const link = document.createElement("a");
      link.href = scope.source_url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = `Original: ${scope.source_url}`;
      content.append(link);
    }
    if (scope.path) paragraph(content, `${kind === "test" ? "Zu prüfender" : "Geplanter"} Seitenpfad: ${scope.path}`);
    content.append(planningTiming(scope.started_at, scope.finished_at, scope.status === "RUNNING"));
    paragraph(content, `Aktueller Schritt: ${scope.step}`);
    if (scope.positions !== null || scope.occurrences !== null)
      paragraph(
        content,
        kind === "test"
          ? `${scope.positions ?? "—"} Originalfähigkeiten · ${scope.occurrences ?? "—"} gespeicherte Prüffälle`
          : `${scope.positions ?? "—"} erfasste Positionen · ${scope.occurrences ?? "—"} Vorkommen`,
      );
    paragraph(content, `Protokolliert: ${scope.model_calls.length} Modellaufrufe · ${scope.corrections} Korrekturen`);
    if (scope.waiting_for.length) paragraph(content, `Wartet auf: ${scope.waiting_for.join(", ")}`);
    if (scope.error) paragraph(content, `Fehler: ${scope.error}`);
    if (scope.blocker_count) paragraph(content, `${scope.blocker_count} dokumentierte Einschränkungen`);
    for (const [index, blocker] of scope.blockers.entries()) {
      const note = document.createElement("details");
      note.dataset.panelKey = `${kind}-planning-${scope.key}-blocker-${index}`;
      const label = document.createElement("summary");
      label.textContent = blocker.subject;
      note.append(label);
      paragraph(note, blocker.reason);
      paragraph(note, `Nächster Schritt: ${blocker.next_action}`);
      content.append(note);
    }
    if (scope.blocker_count > scope.blockers.length) paragraph(content, "Weitere Einschränkungen stehen im vollständigen Planinhalt.");
    for (const call of scope.model_calls) {
      const item = document.createElement("details");
      item.dataset.panelKey = `${kind}-planning-${scope.key}-call-${call.number}`;
      const label = document.createElement("summary");
      const status = { RUNNING: "Läuft", COMPLETED: "Antwort erhalten", FAILED: "Fehlgeschlagen", INTERRUPTED: "Unterbrochen" };
      label.textContent = `Modellaufruf ${call.number} · ${call.kind === "CORRECTION" ? "Korrektur" : "Entwurf"} · ${status[call.status]}`;
      item.append(label, planningTiming(call.started_at, call.finished_at, call.status === "RUNNING"));
      paragraph(item, `${call.model} · Aufwand: ${call.effort}`);
      if (call.error) paragraph(item, call.error);
      if (call.feedback) paragraph(item, `Korrekturgrund: ${call.feedback}`);
      content.append(item);
    }
    if (scope.plan_available) content.append(plan(scope));
    else paragraph(content, "Für diesen Bereich ist kein Planinhalt verfügbar.");
    details.append(content);
  });
  return details;
}
