import type { JobPipelinePhase } from "./generated/models/JobPipelinePhase";
import type { jobTimingDisplay } from "./job-timing-display";
import { planningDetails, planningText } from "./job-website-mapping";

const areas = {
  capture: "Vollständigkeit der Erfassung",
  mapping: "Vollständigkeit des Mappings",
  page_plans: "Übernahme der Funktionen in die Seitenpläne",
  overall_plan: "Vollständigkeit des Gesamtplans",
  implementation: "Umsetzung der Seitenpläne in der Vorschau",
};
const phases: Record<string, string> = {
  "0": "Erfassung",
  "5": "Design",
  "6": "Mapping",
  "1": "Seitenpläne",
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

function findings(parent: HTMLElement, value: unknown, key: string): void {
  if (!Array.isArray(value)) return;
  for (const [index, item] of (value as unknown[]).entries()) {
    const finding = record(item);
    const state = finding.status === "RESOLVED" ? "Behoben" : "Offen";
    const entry = planningDetails(`Befund ${index + 1} · ${state}`, `${key}-finding-${index}`);
    fields(entry, finding, {
      problem: "Problem",
      message: "Problem",
      evidence: "Nachweis",
      expected: "Erwartetes Ergebnis",
      expected_result: "Erwartetes Ergebnis",
      resolution_evidence: "Nachweis zur Bewertung",
    });
    parent.append(entry);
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

function instructionChecks(parent: HTMLElement, value: unknown, key: string): void {
  for (const [identifier, raw] of Object.entries(record(value))) {
    const match = /^phase_(\d+)_instruction_(\d+)$/.exec(identifier);
    if (!match) continue;
    const check = record(raw);
    const state = typeof check.status === "string" ? (statuses[check.status] ?? check.status) : "Noch offen";
    const entry = planningDetails(`${phases[match[1]] ?? "Phase"} · Anweisung ${match[2]} · ${state}`, `${key}-${identifier}`);
    fields(entry, check, { evidence: "Nachweis" });
    parent.append(entry);
  }
}

export function jobIterationAreas(phase: JobPipelinePhase, correction: boolean, timing: ReturnType<typeof jobTimingDisplay>): HTMLElement {
  const content = document.createElement("section");
  const prefix = correction ? "correction" : "inspection";
  for (const [area, label] of Object.entries(areas)) {
    const action = phase.actions.find((entry) => entry.name === `${prefix}:${area}`);
    const value = result(action?.reason);
    const status = action?.status ?? "PENDING";
    const state = correction ? correctionStatus(value, status) : (statuses[status] ?? status);
    const key = `${prefix}-${area}`;
    const details = planningDetails(`${label} · ${state}`, key);
    if (action?.started_at) {
      const duration = document.createElement("p");
      timing.bind(duration, action);
      details.append(duration);
    }
    if (correction) instructions(details, value.instructions, key);
    else {
      fields(details, value, { evidence: "Prüfergebnis" });
      findings(details, value.findings, key);
      instructionChecks(details, value.instruction_checks, key);
    }
    content.append(details);
  }
  return content;
}
