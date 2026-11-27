import type { JobAcceptanceReport } from "./generated/models/JobAcceptanceReport";
import { jobDate } from "./job-format";
import { jobPipelinePhases } from "./job-pipeline-phases";
import { jobAcceptancePlan } from "./job-acceptance-plan";

const labels = { PENDING: "Ausstehend", RUNNING: "Läuft", PASSED: "Bestanden", FAILED: "Fehlgeschlagen", BLOCKED: "Nicht ausführbar" };

export function jobAcceptanceReport(report: JobAcceptanceReport | null | undefined): HTMLElement {
  const section = document.createElement("section");
  section.hidden = !report;
  if (!report) return section;
  section.className = "job-build-progress";
  const heading = document.createElement("h3");
  heading.textContent = "Gemeinsamer automatischer Prüfbericht";
  const summary = document.createElement("p");
  summary.textContent = `${labels[report.status]} · Korrekturrunde ${report.round} · Stand ${report.commit ?? "noch nicht gebaut"}`;
  section.append(heading, summary);
  section.append(jobAcceptancePlan(report.plan));
  if (report.blocked_reason) {
    const blocked = document.createElement("p");
    blocked.textContent = `Blockiert: ${report.blocked_reason}`;
    section.append(blocked);
  }
  for (const round of report.rounds) {
    const history = document.createElement("details");
    const title = document.createElement("summary");
    title.textContent = `Durchlauf ${round.number}`;
    const phases = document.createElement("p");
    phases.textContent = `Durchlauf ${round.number}: ${Object.values(round.phases)
      .map((phase) => `${phase.label}: ${phase.status === "BLOCKED" ? "Blockiert" : labels[phase.status]}`)
      .join(" → ")}`;
    history.append(title, phases, jobPipelinePhases(round.phases), jobAcceptancePlan(round.plan ?? null));
    for (const check of round.checks ?? []) {
      for (const finding of check.findings) {
        const evidence = document.createElement("p");
        evidence.textContent = `${check.label} · ${finding.area}: ${finding.evidence} · Erwartet: ${finding.expected}`;
        history.append(evidence);
      }
    }
    section.append(history);
  }
  const names = new Map(report.checks.map((check) => [check.id, check.label]));
  const list = document.createElement("ol");
  for (const check of report.checks) {
    const item = document.createElement("li");
    item.dataset.status = check.status;
    const title = document.createElement("strong");
    title.textContent = `${check.label} · ${labels[check.status]}${check.reused ? " · Ergebnis übernommen" : ""}`;
    const expected = document.createElement("p");
    expected.textContent = `Erwartet: ${check.expected}`;
    const method = document.createElement("p");
    method.textContent = `Methode: ${check.method}`;
    item.append(title, method, expected);
    if (check.waiting_for.length) {
      const pending = document.createElement("p");
      pending.textContent = `Voraussetzungen ausstehend: ${check.waiting_for.map((name) => names.get(name) ?? name).join(", ")}`;
      item.append(pending);
    }
    for (const finding of check.findings) {
      const text = document.createElement("p");
      text.textContent = `${finding.area}: ${finding.evidence} · Erwartet: ${finding.expected}`;
      item.append(text);
    }
    const evidence = document.createElement("details");
    const label = document.createElement("summary");
    label.textContent = `Prüfbeleg · ${jobDate(check.checked_at)}`;
    const content = document.createElement("pre");
    content.textContent = check.evidence;
    evidence.append(label, content);
    item.append(evidence);
    list.append(item);
  }
  section.append(list);
  return section;
}
