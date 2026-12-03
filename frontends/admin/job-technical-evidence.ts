import type { JobPipelineAction } from "./generated/models/JobPipelineAction";
import { cleanupReport, findingDescription } from "./job-cleanup-findings";

function diagnosticText(value: unknown): string {
  if (typeof value === "string") return value;
  if (Array.isArray(value)) return (value as unknown[]).map(diagnosticText).join("\n");
  if (typeof value === "object" && value !== null) {
    return Object.entries(value as Record<string, unknown>)
      .map(([key, item]) => `${key}: ${diagnosticText(item)}`)
      .join("\n");
  }
  return String(value);
}

export function technicalEvidence(action: JobPipelineAction): HTMLElement {
  const report = cleanupReport(action);
  const root = document.createElement("div");
  if (report) {
    const summary = document.createElement("p");
    summary.textContent = action.status === "PASSED" ? "Keine Befunde." : `${report.findings.length} konkrete Befunde:`;
    const list = document.createElement("ul");
    for (const finding of report.findings) {
      const item = document.createElement("li");
      item.textContent = findingDescription(finding);
      list.append(item);
    }
    const details = document.createElement("details");
    const heading = document.createElement("summary");
    heading.textContent = "Vollständiger Werkzeugaufruf und Ausgabe";
    const output = document.createElement("pre");
    output.textContent = report.evidence;
    details.append(heading, output);
    root.append(summary, list, details);
    return root;
  }
  const text = document.createElement("pre");
  let value = action.reason ?? "Keine weiteren Befunde protokolliert.";
  try {
    const decoded: unknown = JSON.parse(value);
    if (typeof decoded === "object" && decoded !== null) {
      if ("prompt" in decoded && typeof decoded.prompt === "string") {
        for (const [label, content] of [
          ["Modellprompt", decoded.prompt],
          ["Modellausgabe", "output" in decoded && typeof decoded.output === "string" ? decoded.output : "Noch keine abschließende Antwort."],
        ]) {
          const panel = document.createElement("details");
          const heading = document.createElement("summary");
          heading.textContent = label;
          const body = document.createElement("pre");
          body.textContent = content;
          panel.append(heading, body);
          root.append(panel);
        }
      }
      if ("changes" in decoded && Array.isArray(decoded.changes)) {
        const summary = document.createElement("p");
        summary.textContent =
          action.status === "RUNNING"
            ? "Modellaufruf läuft; die Änderungen werden anschließend protokolliert."
            : `${decoded.changes.length} Dateien geändert · Korrekturerfolg noch durch Werkzeugprüfung zu bestätigen.`;
        root.append(summary);
        for (const change of decoded.changes as unknown[]) {
          if (typeof change !== "object" || change === null || !("path" in change) || !("diff" in change)) continue;
          const details = document.createElement("details");
          const heading = document.createElement("summary");
          heading.textContent = String(change.path);
          const diff = document.createElement("pre");
          diff.textContent = String(change.diff);
          details.append(heading, diff);
          root.append(details);
        }
        const output = document.createElement("details");
        const heading = document.createElement("summary");
        heading.textContent = "Vollständiges Korrekturprotokoll";
        text.textContent = diagnosticText(decoded);
        output.append(heading, text);
        root.append(output);
        return root;
      }
      value = diagnosticText(decoded);
    }
  } catch {
    value = action.reason ?? value;
  }
  text.textContent = value;
  return text;
}
