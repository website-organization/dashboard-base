import type { JobPipelinePhase } from "./generated/models/JobPipelinePhase";
import type { jobTimingDisplay } from "./job-timing-display";
import { jobDate, jobDuration } from "./job-format";
import { jobPhaseActionName } from "./job-phase-action-names";
import { jobIterationAreas } from "./job-iteration-areas";
import { jobMediaPreparation } from "./job-media-preparation";
import { technicalCleanup } from "./job-technical-cleanup";
import { adminChangePhase } from "./job-admin-change";

export const phaseStatuses = {
  UNKNOWN: "Nicht überliefert",
  PENDING: "Ausstehend",
  RUNNING: "Läuft",
  PASSED: "Bestanden",
  FAILED: "Fehlgeschlagen",
  BLOCKED: "Nicht ausgeführt",
  NOT_CHECKABLE: "Nicht überprüfbar",
  COMPLETED: "Abgeschlossen",
  REUSED: "Übernommen",
};
function proof(value: string, key: string): HTMLDetailsElement {
  const details = document.createElement("details");
  details.dataset.panelKey = key;
  const title = document.createElement("summary");
  title.textContent = "Technischer Befund";
  details.append(title);
  let rendered = false;
  details.addEventListener("toggle", () => {
    if (!details.open || rendered) return;
    rendered = true;
    const text = document.createElement("pre");
    text.textContent = value;
    details.append(text);
  });
  return details;
}

export function jobPhaseContent(
  phase: JobPipelinePhase,
  index: number,
  extra: HTMLElement,
  independent: boolean,
  timingDisplay: ReturnType<typeof jobTimingDisplay>,
): HTMLElement {
  const root = document.createElement("div");
  if (phase.agent_instructions) {
    const rules = proof(phase.agent_instructions, `phase-${index}-agent-instructions`);
    rules.querySelector("summary")!.textContent = "Geladene AGENTS.md und gemeinsame Regeln des Modellprompts";
    root.append(rules);
  }
  if (phase.admin_change != null && index !== 7) {
    if (phase.reason) {
      const reason = document.createElement("p");
      reason.textContent = `Ausführungsfehler: ${phase.reason}`;
      root.append(reason);
    }
    root.append(adminChangePhase(phase.admin_change, index, timingDisplay));
    if (index === 9) root.append(jobMediaPreparation(phase, timingDisplay));
    return root;
  }
  if (index === 7) {
    root.append(technicalCleanup(phase, timingDisplay));
    return root;
  }
  if (index === 9) root.append(jobMediaPreparation(phase, timingDisplay));
  const iteration = independent && (index === 4 || index === 8);
  const structured = [0, 2, 4].includes(index) || iteration;
  if (iteration) root.append(jobIterationAreas(phase, index === 8, timingDisplay));
  if (structured) root.append(extra);
  const technical = document.createElement(structured ? "details" : "div");
  if (structured) {
    technical.dataset.panelKey = `phase-${index}-technical`;
    const summary = document.createElement("summary");
    summary.textContent = index === 4 || index === 8 ? "Technisches Protokoll" : "Verarbeitungsschritte und technische Befunde";
    technical.append(summary);
  }
  if (phase.reason) {
    const reason = document.createElement("p");
    reason.textContent = phase.reason;
    technical.append(reason);
  }
  const actions = document.createElement("ul");
  for (const [number, action] of phase.actions.entries()) {
    if (iteration && /^(inspection|correction):/.test(action.name)) continue;
    const entry = document.createElement("li");
    entry.textContent = `${jobPhaseActionName(action.name)}: ${phaseStatuses[action.status]}${action.reused ? " · Übernommen" : ""}`;
    const time = document.createElement("p");
    time.textContent = `Start: ${jobDate(action.started_at ?? null)} · Ende: ${jobDate(action.finished_at ?? null)}`;
    if (action.started_at && (action.finished_at || action.status === "RUNNING"))
      time.append(document.createTextNode(` · Dauer: ${jobDuration(action.started_at, action.finished_at ?? null)}`));
    entry.append(time);
    if (action.reason) entry.append(proof(action.reason, `phase-${index}-action-${number}`));
    actions.append(entry);
  }
  if (actions.childElementCount) technical.append(actions);
  else {
    const empty = document.createElement("p");
    empty.textContent =
      phase.status === "UNKNOWN"
        ? "Aktionsdetails nicht mehr überliefert."
        : phase.finished_at
          ? "Für diesen Durchlauf wurden keine einzelnen Arbeitsschritte protokolliert."
          : "Noch keine Aktionen protokolliert.";
    technical.append(empty);
  }
  if (phase.findings && phase.findings !== "[]") technical.append(proof(phase.findings, `phase-${index}-findings`));
  if (!iteration || actions.childElementCount || phase.reason || (phase.findings && phase.findings !== "[]")) root.append(technical);
  if (!structured) root.append(extra);
  return root;
}
