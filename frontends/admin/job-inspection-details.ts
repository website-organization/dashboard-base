import type { jobTimingDisplay } from "./job-timing-display";
import { jobInspectionCalls } from "./job-inspection-calls";
import { inspectionRecords, jobInspectionCategories, jobInspectionElements } from "./job-inspection-elements";
import { planningDetails, planningText } from "./job-website-mapping";
import "./job-inspection-details.css";
import { jobInspectionContext } from "./job-inspection-context";

export function jobInspectionDetails(
  parent: HTMLElement,
  value: Record<string, unknown>,
  key: string,
  timing: ReturnType<typeof jobTimingDisplay>,
): void {
  if (!value.errors && Array.isArray(value.findings)) {
    const previous = inspectionRecords(value.findings);
    value = {
      ...value,
      errors: previous.filter((entry) => entry.status !== "DOCUMENTED" && entry.status !== "RESOLVED" && entry.status !== "NOTED"),
      interesting: previous.filter((entry) => entry.status === "DOCUMENTED"),
      notes: previous.filter((entry) => entry.status === "RESOLVED" || entry.status === "NOTED"),
      categories_ready: typeof value.evidence === "string",
    };
  }
  const templates = inspectionRecords(value.prompt_templates);
  function prompt(stage: string, fallback: string): void {
    const template = templates.find((entry) => entry.stage === stage);
    jobInspectionCalls(parent, value.model_calls, key, timing, stage, typeof template?.prompt === "string" ? template.prompt : fallback);
  }
  prompt("PLAN", "Lege selbst eine kleine sinnvolle Stichprobe fest und erstelle ihre vollständige Prüfliste in einer Antwort.");
  jobInspectionElements(parent, value, key);
  prompt(
    "CHECK",
    "Prüfe die festgelegte Liste. Ordne jedes Element genau einmal Fehler, Interessant oder Notizen zu. Liefere alle drei Listen gemeinsam.",
  );
  jobInspectionCategories(parent, value, key);
  jobInspectionContext(parent, value, key);
  prompt("RESULT", "Formuliere aus der unveränderten Prüfliste und den drei Listen das Ergebnis. Nur echte Fehler verhindern das Bestehen.");
  const result = planningDetails("Ergebnis", key + "-result");
  result.className = "job-inspection-section";
  result.append(planningText(typeof value.evidence === "string" ? value.evidence : "Das Ergebnis erscheint nach Prompt 3."));
  parent.append(result);
}
