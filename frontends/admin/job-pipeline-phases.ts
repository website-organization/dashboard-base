import type { jobTimingDisplay } from "./job-timing-display";
import type { JobPipelinePhase } from "./generated/models/JobPipelinePhase";
import { jobDate, jobDuration } from "./job-format";
import { jobPhaseActionName } from "./job-phase-action-names";
import { jobIterationAreas } from "./job-iteration-areas";
import { cleanupTitle, cleanupWindow, technicalCleanup } from "./job-technical-cleanup";
import { phaseCopyControls } from "./job-phase-copy";
import { actionLink } from "./action-link";

const labels = {
  UNKNOWN: "Nicht überliefert",
  PENDING: "Ausstehend",
  RUNNING: "Läuft",
  PASSED: "Bestanden",
  FAILED: "Fehlgeschlagen",
  BLOCKED: "Nicht ausführbar",
  COMPLETED: "Abgeschlossen",
  REUSED: "Übernommen",
};
const names = ["Erfassung", "Nachbauplanung", "Umsetzung", "Prüfplanerstellung", "Prüfung"];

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

export function jobPipelinePhases(
  records: { [key: string]: JobPipelinePhase },
  extra: (index: number) => HTMLElement,
  timingDisplay: ReturnType<typeof jobTimingDisplay>,
  compact = false,
  round?: number,
  retry?: (index: number, generation: number) => Promise<void>,
): HTMLElement {
  const list = document.createElement("ol");
  list.className = "job-phases";
  const independent = Boolean(records["8"]);
  const order = independent
    ? records["1"]
      ? [0, 5, 6, 1, 2, 7, 4, 8]
      : [0, 5, 6, 2, 7, 4, 8]
    : records["5"] || records["6"]
      ? [0, 5, 6, 1, 2, 3, 4]
      : [0, 1, 2, 3, 4];
  if (!independent && records["7"]) order.splice(order.indexOf(3), 0, 7);
  for (const [position, index] of order.entries()) {
    const name = records[String(index)]?.label ?? names[index] ?? "Planung";
    const phase: JobPipelinePhase = records[String(index)] ?? {
      label: name,
      status: "PENDING",
      started_at: null,
      finished_at: null,
      reused: false,
      actions: [],
    };
    const item = document.createElement("li");
    item.dataset.status = phase.status;
    const details = document.createElement("details");
    details.dataset.panelKey = `phase-${index}`;
    const title = document.createElement("summary");
    const label = document.createElement("strong");
    label.textContent = index === 7 ? cleanupTitle(phase) : `${name} · ${labels[phase.status]}${phase.reused ? " · Übernommen" : ""}`;
    const timing = document.createElement("span");
    timing.className = "job-phase-timing";
    timingDisplay.bind(timing, index === 7 ? cleanupWindow(phase) : phase);
    title.append(label, timing, phaseCopyControls(details, name, position + 1, round));
    if (retry && !compact) {
      const button = actionLink("Erneut versuchen", () => retry(index, phase.retry_generation ?? 0));
      button.disabled = phase.can_retry !== true;
      button.setAttribute("aria-label", `${name} erneut versuchen`);
      button.addEventListener("click", (event) => event.stopPropagation());
      title.append(button);
    }
    details.append(title);
    if (compact) {
      const note = document.createElement("p");
      note.textContent = "Detaildaten wurden gelöscht.";
      details.append(note);
      item.append(details);
      list.append(item);
      continue;
    }
    if (index === 7) {
      details.append(technicalCleanup(phase, timingDisplay));
      item.append(details);
      list.append(item);
      continue;
    }
    const iteration = independent && (index === 4 || index === 8);
    const structured = [0, 2, 4].includes(index) || iteration;
    if (iteration) details.append(jobIterationAreas(phase, index === 8, timingDisplay));
    if (structured) details.append(extra(index));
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
      entry.textContent = `${jobPhaseActionName(action.name)}: ${labels[action.status]}${action.reused ? " · Übernommen" : ""}`;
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
    if (!iteration || actions.childElementCount || phase.reason || (phase.findings && phase.findings !== "[]")) details.append(technical);
    if (!structured) details.append(extra(index));
    item.append(details);
    list.append(item);
  }
  return list;
}
