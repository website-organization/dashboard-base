import type { JobAcceptanceCheck } from "./generated/models/JobAcceptanceCheck";
import { jobCheckDetails } from "./job-check-details";

const labels = { PENDING: "Ausstehend", RUNNING: "Läuft", PASSED: "Bestanden", FAILED: "Mit Befunden", BLOCKED: "Nicht ausführbar" };

export function jobCheckOverview(checks: JobAcceptanceCheck[]): HTMLElement {
  const section = document.createElement("details");
  section.dataset.panelKey = "website-wide-checks";
  const title = document.createElement("summary");
  title.textContent = `Websiteweite Prüfungen · ${checks.filter((check) => check.status === "PASSED").length} von ${checks.length} bestanden`;
  section.append(title);
  const names = new Map(checks.map((check) => [check.id, check.label]));
  for (const check of checks) {
    const details = document.createElement("details");
    details.className = "job-inspection-check";
    details.dataset.panelKey = `check-${check.id}`;
    details.dataset.status = check.status;
    const summary = document.createElement("summary");
    const count = check.findings.length;
    summary.textContent = `${check.label} · ${labels[check.status]} · ${count} ${count === 1 ? "Befund" : "Befunde"}`;
    details.append(summary);
    let rendered = false;
    details.addEventListener("toggle", () => {
      if (!details.open || rendered) return;
      rendered = true;
      details.append(jobCheckDetails(check, names));
    });
    section.append(details);
  }
  return section;
}
