import type { JobPipelinePhase } from "./generated/models/JobPipelinePhase";
import type { jobTimingDisplay } from "./job-timing-display";
import { mediaComparison } from "./job-media-comparison";
import { planningDetails, planningText } from "./job-website-mapping";

const labels: Record<string, string> = {
  PENDING: "Ausstehend",
  RUNNING: "In Bearbeitung",
  COMPLETED: "Abgeschlossen",
  FAILED: "Fehlgeschlagen",
  SKIPPED: "Übersprungen",
  APPROVED: "Vorgabe erfüllt",
  REWORK: "Überarbeitung erforderlich",
  UNREVIEWED: "Bewertung ausstehend",
  GENERATED: "Erzeugt",
  SELECTED: "Zur Einbindung ausgewählt",
};

function image(url: string, label: string): HTMLImageElement {
  const element = document.createElement("img");
  element.src = url;
  element.alt = label;
  element.loading = "lazy";
  element.style.maxWidth = "min(100%, 480px)";
  element.style.maxHeight = "320px";
  element.style.objectFit = "contain";
  return element;
}

export function jobMediaPreparation(phase: JobPipelinePhase, timing: ReturnType<typeof jobTimingDisplay>): HTMLElement {
  const root = document.createElement("section");
  const media = phase.media_preparation ?? [];
  root.append(
    planningText(
      media.length
        ? `${media.filter((entry) => ["COMPLETED", "SKIPPED"].includes(entry.status)).length}/${media.length} Medien bearbeitet` +
            ` · ${media.filter((entry) => entry.status === "SKIPPED").length} übersprungen`
        : phase.status === "BLOCKED"
          ? "Keine Medienaufträge gestartet."
          : "Keine Medienaufträge erforderlich.",
    ),
  );
  for (const medium of media) {
    const detail = planningDetails(`${medium.label || medium.original_path} · ${labels[medium.status] ?? medium.status}`, `medium-${medium.id}`);
    if (medium.original_url) {
      const thumbnail = image(`${medium.original_url}?thumbnail=true`, "Originalvorschau");
      thumbnail.style.width = "64px";
      thumbnail.style.height = "48px";
      thumbnail.style.verticalAlign = "middle";
      thumbnail.style.marginInlineEnd = "12px";
      detail.querySelector("summary")!.prepend(thumbnail);
      detail.append(planningText(`Original: ${medium.original_path}`));
      if (!medium.variants.length) detail.append(image(medium.original_url, "Originalmedium"));
    } else detail.append(planningText(medium.status === "SKIPPED" ? "Keine Originaldatei verfügbar" : "Neues Medium ohne Originalreferenz"));
    const time = document.createElement("p");
    timing.bind(time, { started_at: medium.started_at ?? null, finished_at: medium.finished_at ?? null });
    detail.append(planningText(`Vorgabe: ${medium.instruction}`), time);
    const prompt = planningDetails("Vollständiger Modellprompt", `medium-${medium.id}-prompt`);
    const request = document.createElement("pre");
    request.textContent = medium.prompt;
    request.style.whiteSpace = "pre-wrap";
    request.style.overflowWrap = "anywhere";
    prompt.append(request);
    detail.append(prompt);
    for (const variant of medium.variants) {
      const approved = variant.id === medium.approved_variant;
      const item = planningDetails(
        `Variante ${variant.id} · ${approved ? "Verwendetes Ergebnis" : (labels[variant.status] ?? variant.status)}`,
        `medium-${medium.id}-${variant.id}`,
      );
      item.open = true;
      item.append(mediaComparison(medium.original_url, variant.image_url));
      if (variant.instruction) item.append(planningText(`Maßnahme: ${variant.instruction}`));
      if (variant.review) item.append(planningText(`Bewertung: ${variant.review}`));
      detail.append(item);
    }
    if (medium.error) detail.append(planningText(`${medium.status === "SKIPPED" ? "Hinweis" : "Ausführungsfehler"}: ${medium.error}`));
    if (medium.output) detail.append(planningText(`Modellantwort: ${medium.output}`));
    root.append(detail);
  }
  return root;
}
