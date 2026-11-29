import type { JobAcceptanceCheck } from "./generated/models/JobAcceptanceCheck";
import { jobDate } from "./job-format";

function explanation(evidence: string): string {
  try {
    const value: unknown = JSON.parse(evidence);
    if (typeof value === "object" && value !== null) {
      if ("message" in value && typeof value.message === "string") return value.message;
      if ("code" in value && value.code === "media-not-prepared") return "Vorgesehene Mediendateien fehlen.";
      if ("code" in value && value.code === "media-extension-mismatch") return "Dateiendung und tatsächliches Bildformat unterscheiden sich.";
      if ("code" in value && typeof value.code === "string") return value.code;
    }
  } catch {
    return evidence;
  }
  return "Der Prüfbeleg enthält einen offenen Befund.";
}

export function jobCheckDetails(check: JobAcceptanceCheck, labels: Map<string, string> = new Map()): HTMLElement {
  const section = document.createElement("div");
  const method = document.createElement("p");
  method.textContent = `Prüfmethode: ${check.method}`;
  const expected = document.createElement("p");
  expected.textContent = `Erwartet: ${check.expected}`;
  section.append(method, expected);
  if (check.waiting_for.length) {
    const waiting = document.createElement("p");
    waiting.textContent = `Voraussetzungen: ${check.waiting_for.map((id) => labels.get(id) ?? id).join(", ")}`;
    section.append(waiting);
  }
  const groups = new Map<string, { paths: Set<string>; total: number }>();
  for (const finding of check.findings) {
    const message = explanation(finding.evidence);
    const group = groups.get(message) ?? { paths: new Set<string>(), total: 0 };
    group.paths.add(finding.area);
    group.total++;
    groups.set(message, group);
  }
  for (const [message, group] of groups) {
    const details = document.createElement("details");
    details.dataset.panelKey = message;
    const title = document.createElement("summary");
    title.textContent = `${group.total} Befund${group.total === 1 ? "" : "e"} · ${message.slice(0, 140)}${message.length > 140 ? " …" : ""}`;
    details.append(title);
    let rendered = false;
    details.addEventListener("toggle", () => {
      if (!details.open || rendered) return;
      rendered = true;
      const text = document.createElement("p");
      text.textContent = message;
      const paths = document.createElement("ul");
      for (const path of group.paths) {
        const item = document.createElement("li");
        item.textContent = path;
        paths.append(item);
      }
      details.append(text, paths);
    });
    section.append(details);
  }
  if (!groups.size) {
    const result = document.createElement("p");
    result.textContent = check.status === "PASSED" ? "Keine offenen Befunde." : "Für diese Prüfung liegt noch kein abschließendes Ergebnis vor.";
    section.append(result);
  }
  const proof = document.createElement("details");
  proof.dataset.panelKey = "proof";
  const title = document.createElement("summary");
  title.textContent = `Technischer Beleg · ${jobDate(check.checked_at)}`;
  proof.append(title);
  let rendered = false;
  proof.addEventListener("toggle", () => {
    if (!proof.open || rendered) return;
    rendered = true;
    const text = document.createElement("pre");
    text.textContent = check.evidence;
    proof.append(text);
  });
  section.append(proof);
  return section;
}
