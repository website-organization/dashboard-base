import type { OriginalEvidenceDetail } from "./generated/models/OriginalEvidenceDetail";

const labels: Record<string, string> = {
  CAPTURED_TEXT_NOT_RENDERED: "Erfasster Text erscheint nicht im gerenderten Original",
  RENDERED_TEXT_NOT_CAPTURED: "Zusätzlicher Text im gerenderten Original",
  TITLE_DIFFERS: "Abweichender Seitentitel",
  LANGUAGE_DIFFERS: "Abweichende Seitensprache",
  RENDERED_LINK_NOT_CAPTURED: "Zusätzlicher Link im gerenderten Original",
  CAPTURED_LINK_NOT_RENDERED: "Erfasster Link erscheint nicht im gerenderten Original",
  RENDERED_CONTROL_NOT_CAPTURED: "Zusätzliches Bedienelement im gerenderten Original",
  RESOURCE_MISSING: "Angeforderte Originaldatei fehlt noch im gesicherten Bestand",
  RESOURCE_AMBIGUOUS: "Originaldatei besitzt mehrere nicht eindeutig zugeordnete Varianten",
  RESOURCE_BLOCKED: "Originalanforderung konnte nicht aus dem gesicherten Bestand ausgeführt werden",
  RENDER_ERROR: "Ausführungsfehler im Original",
};

export function originalFindings(records: OriginalEvidenceDetail["findings"]): HTMLElement {
  const section = document.createElement("section");
  const heading = document.createElement("h3");
  heading.textContent = `Aufgezeichnete Befunde (${records.length})`;
  section.append(heading);
  for (const record of records) {
    if (!record || typeof record !== "object" || Array.isArray(record)) throw new Error("Originalbefund ist nicht lesbar.");
    const fields = record as Record<string, unknown>;
    const kind = fields.kind;
    const value = fields.value;
    const width = fields.width;
    const details = document.createElement("details");
    const summary = document.createElement("summary");
    const label = typeof kind === "string" ? (labels[kind] ?? kind) : "Originalbefund";
    summary.textContent = label + (typeof width === "number" ? ` · ${width}px` : "");
    const content = document.createElement("pre");
    content.textContent = typeof value === "string" ? value : JSON.stringify(value, null, 2);
    details.append(summary, content);
    section.append(details);
  }
  return section;
}
