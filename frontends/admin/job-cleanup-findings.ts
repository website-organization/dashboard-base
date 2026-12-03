import type { JobPipelineAction } from "./generated/models/JobPipelineAction";
import type { JobPipelinePhase } from "./generated/models/JobPipelinePhase";

interface Finding {
  path: string;
  rule: string;
  message: string;
  line?: number;
  column?: number;
}
interface Report {
  findings: Finding[];
  evidence: string;
}

export function cleanupReport(action?: JobPipelineAction): Report | null {
  try {
    const value: unknown = JSON.parse(action?.reason ?? "null");
    if (typeof value !== "object" || value === null || !("findings" in value) || !("evidence" in value)) return null;
    if (!Array.isArray(value.findings) || typeof value.evidence !== "string") return null;
    const findings = value.findings.filter(
      (item: unknown): item is Finding =>
        typeof item === "object" &&
        item !== null &&
        "path" in item &&
        typeof item.path === "string" &&
        "rule" in item &&
        typeof item.rule === "string" &&
        "message" in item &&
        typeof item.message === "string",
    );
    return { findings, evidence: value.evidence };
  } catch {
    return null;
  }
}

function identity(finding: Finding): string {
  const message = ["bounds", "formatting"].includes(finding.rule) ? "" : finding.message;
  return JSON.stringify([finding.path, finding.rule, message]);
}

export function findingDescription(finding: Finding): string {
  const position = finding.line ? ` · Zeile ${finding.line}${finding.column ? `, Spalte ${finding.column}` : ""}` : "";
  return `${finding.path}${position} · ${finding.rule}: ${finding.message}`;
}

export function cleanupCorrectionReport(phase: JobPipelinePhase, number: number): HTMLElement {
  const root = document.createElement("div");
  const nextCheck = phase.actions.find((action) => action.name === `technical:${number + 1}:check`);
  const explanation = document.createElement("p");
  explanation.textContent =
    "Eine angewendete Änderung gilt erst nach der nächsten Werkzeugprüfung als korrigiert. " +
    "Diese Nachprüfung startet die nächste Subschleife; ein weiterer Korrekturversuch ist nur bei verbleibenden Befunden nötig.";
  root.append(explanation);
  const list = document.createElement("ul");
  let corrected = 0;
  let remaining = 0;
  let pending = 0;
  let added = 0;
  for (const tool of ["lint", "typescript", "formatting", "bounds"]) {
    const before = phase.actions.find((action) => action.name === `technical:${number}:check:${tool}`);
    const after = phase.actions.find((action) => action.name === `technical:${number + 1}:check:${tool}`);
    const original = cleanupReport(before);
    const current = cleanupReport(after);
    const counts = new Map<string, number>();
    for (const finding of current?.findings ?? []) counts.set(identity(finding), (counts.get(identity(finding)) ?? 0) + 1);
    for (const finding of original?.findings ?? []) {
      const key = identity(finding);
      const count = counts.get(key) ?? 0;
      const checked =
        after?.status === "PASSED" || (after?.status === "FAILED" && current && !current.findings.some((item) => item.path === "Website"));
      const status = !checked ? "Noch nicht nachgeprüft" : count ? "Weiterhin vorhanden" : "Korrigiert";
      if (!checked) pending++;
      else if (count) remaining++;
      else corrected++;
      counts.set(key, Math.max(0, count - 1));
      const item = document.createElement("li");
      item.textContent = `${status} · ${findingDescription(finding)}`;
      list.append(item);
    }
    for (const finding of current?.findings ?? []) {
      const key = identity(finding);
      if (!(counts.get(key) ?? 0)) continue;
      added++;
      counts.set(key, (counts.get(key) ?? 0) - 1);
      const item = document.createElement("li");
      item.textContent = `Neu in der Nachprüfung · ${findingDescription(finding)}`;
      list.append(item);
    }
  }
  const summary = document.createElement("p");
  summary.textContent = `${corrected} korrigiert · ${remaining} weiterhin vorhanden · ${added} neu · ${pending} noch nicht nachgeprüft.`;
  if (!list.childElementCount) summary.textContent = nextCheck ? "Einzelbefunde stehen in den Werkzeugdiagnosen." : "Nachprüfung ausstehend.";
  root.append(summary, list);
  return root;
}
