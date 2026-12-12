import type { JobPipelinePhase } from "./generated/models/JobPipelinePhase";
import type { jobTimingDisplay } from "./job-timing-display";
import { planningDetails, planningText } from "./job-website-mapping";
import { jobInspectionDetails } from "./job-inspection-details";
import { jobViewInspection } from "./job-view-inspection";

const areas = {
  capture: "Stichprobe der Erfassung",
  mapping: "Stichprobe des Mappings",
  overall_plan: "Vollständigkeit von Design und Zielseiten",
  implementation: "Stichprobe der Umsetzung in der Vorschau",
};
const phases: Record<string, string> = {
  "0": "Erfassung",
  "5": "Design",
  "6": "Mapping",
  "2": "Umsetzung",
  "7": "Technische Bereinigung",
  "4": "Prüfung",
  "8": "Korrekturplanung",
};
const statuses: Record<string, string> = {
  PENDING: "Noch nicht geprüft",
  RUNNING: "Prüfung läuft",
  PASSED: "Bestanden",
  FAILED: "Probleme festgestellt",
  BLOCKED: "Prüfung nicht ausführbar",
  NOT_CHECKABLE: "Nicht überprüfbar",
  COMPLETED: "Abgeschlossen",
  REUSED: "Übernommen",
};

function record(value: unknown): Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value) ? (value as Record<string, unknown>) : {};
}

function result(reason: string | null | undefined): Record<string, unknown> {
  try {
    const value: unknown = JSON.parse(reason ?? "{}");
    return record(value);
  } catch {
    return {};
  }
}

function fields(parent: HTMLElement, value: Record<string, unknown>, labels: Record<string, string>): void {
  for (const [key, label] of Object.entries(labels)) {
    const text = value[key];
    if (typeof text === "string" && text) parent.append(planningText(`${label}: ${text}`));
  }
}

function instructions(parent: HTMLElement, value: unknown, key: string): void {
  for (const [phase, entries] of Object.entries(record(value))) {
    if (!Array.isArray(entries)) continue;
    const group = planningDetails(phases[phase] ?? phase, `${key}-target-${phase}`);
    for (const item of entries as unknown[]) {
      const instruction = document.createElement("div");
      fields(instruction, record(item), { problem: "Problem", change: "Erforderliche Änderung", expected_result: "Erwartetes Ergebnis" });
      group.append(instruction);
    }
    parent.append(group);
  }
}

function correctionStatus(value: Record<string, unknown>, status: string): string {
  if (value.required === false && status === "COMPLETED") return "Kein Korrekturplan erforderlich";
  if (value.planned === true && status === "COMPLETED") return "Korrekturplan vorhanden";
  if (status === "RUNNING") return "Korrekturplan wird erstellt";
  if (status === "FAILED" || status === "BLOCKED") return "Korrekturplan fehlt · Planung fehlgeschlagen";
  return "Korrekturplan noch offen";
}

export function jobIterationAreas(phase: JobPipelinePhase, correction: boolean, timing: ReturnType<typeof jobTimingDisplay>): HTMLElement {
  const content = document.createElement("section");
  const prefix = correction ? "correction" : "inspection";
  for (const [area, label] of Object.entries(areas)) {
    const action = phase.actions.find((entry) => entry.name === `${prefix}:${area}`);
    if (area === "overall_plan" && !action) continue;
    const value = result(action?.reason);
    const status = action?.status ?? "PENDING";
    const state = correction ? correctionStatus(value, status) : value.not_executed === true ? "Nicht ausgeführt" : (statuses[status] ?? status);
    const key = `${prefix}-${area}`;
    if (!correction && area === "implementation" && value.view_inspection) {
      content.append(jobViewInspection(record(value.view_inspection), status, key, timing));
      continue;
    }
    const details = planningDetails(`${label} · ${state}`, key);
    if (action?.started_at) {
      const duration = document.createElement("p");
      timing.bind(duration, action);
      details.append(duration);
    }
    if (correction) instructions(details, value.instructions, key);
    else if (value.not_executed === true) {
      details.append(planningText(typeof value.evidence === "string" ? value.evidence : "Die Umsetzung wurde nicht ausgeführt."));
    } else {
      jobInspectionDetails(details, value, key, timing);
    }
    content.append(details);
  }
  return content;
}
