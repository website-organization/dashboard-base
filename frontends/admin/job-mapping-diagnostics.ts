import type { JobWebsitePlanningStage } from "./generated/models/JobWebsitePlanningStage";
import { planningDetails, planningText } from "./job-website-mapping";

export function jobMappingDiagnostics(stage: JobWebsitePlanningStage): HTMLElement {
  const content = document.createElement("section");
  for (const error of stage.validation_errors ?? []) content.append(planningText(`Prüffehler: ${error}`));
  if (!stage.attempted_response) {
    if (stage.status === "FAILED") content.append(planningText("Für diesen Durchlauf wurden keine abgelehnten Mappingantworten gespeichert."));
    return content;
  }
  try {
    const parsed: unknown = JSON.parse(stage.attempted_response);
    if (!Array.isArray(parsed)) return content;
    for (const value of parsed as unknown[]) {
      if (!value || typeof value !== "object") continue;
      const entry = value as Record<string, unknown>;
      const number = typeof entry.batch === "number" ? entry.batch : "Unbekannt";
      const details = planningDetails(`Paket ${number} · Antwort abgelehnt`, `mapping-failed-batch-${number}`);
      for (const error of Array.isArray(entry.errors) ? (entry.errors as unknown[]) : [])
        if (typeof error === "string") details.append(planningText(error));
      const expected = Array.isArray(entry.expected_ids) ? entry.expected_ids.length : 0;
      details.append(planningText(`${expected} Katalogeinträge beauftragt`));
      if (typeof entry.raw_response === "string") {
        const raw = planningDetails("Vollständige Modellantwort · nicht übernommen", `mapping-failed-response-${number}`);
        const text = document.createElement("pre");
        text.textContent = entry.raw_response;
        raw.append(text);
        details.append(raw);
      } else details.append(planningText("Keine Modellantwort verfügbar; der Aufruf scheiterte vor der Auslieferung."));
      content.append(details);
    }
  } catch {
    content.append(planningText("Gespeicherte Fehlerdiagnose konnte nicht gelesen werden."));
  }
  return content;
}
