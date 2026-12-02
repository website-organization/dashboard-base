import type { JobPipelineAction } from "./generated/models/JobPipelineAction";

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
  const text = document.createElement("pre");
  let value = action.reason ?? "Keine weiteren Befunde protokolliert.";
  try {
    const decoded: unknown = JSON.parse(value);
    if (typeof decoded === "object" && decoded !== null) value = diagnosticText(decoded);
  } catch {
    value = action.reason ?? value;
  }
  text.textContent = value;
  return text;
}
