import type { JobAdminChangePhase } from "./generated/models/JobAdminChangePhase";
import type { JobAdminChangeCall } from "./generated/models/JobAdminChangeCall";
import type { JobAdminChangeGoal } from "./generated/models/JobAdminChangeGoal";
import type { jobTimingDisplay } from "./job-timing-display";
import { planningDetails, planningText, whenPlanningOpens } from "./job-website-mapping";

type Timing = ReturnType<typeof jobTimingDisplay>;
const statuses: Record<string, string> = { PENDING: "Ausstehend", RUNNING: "Läuft", COMPLETED: "Abgeschlossen", FAILED: "Fehlgeschlagen" };

function textDetails(label: string, value: string, key: string): HTMLElement {
  const details = planningDetails(label, key);
  whenPlanningOpens(details, () => {
    const text = document.createElement("pre");
    text.textContent = value;
    details.append(text);
  });
  return details;
}

function calls(parent: HTMLElement, entries: JobAdminChangeCall[], key: string, timing: Timing): void {
  for (const [index, call] of entries.entries()) {
    const details = planningDetails(`Prompt ${index + 1} · ${statuses[call.status] ?? call.status}`, `${key}-call-${index}`);
    const time = document.createElement("p");
    timing.bind(time, { started_at: call.started_at, finished_at: call.finished_at ?? null });
    details.append(time, textDetails("Prompt", call.prompt, `${key}-prompt-${index}`));
    if (call.output != null) details.append(textDetails("Modellantwort", call.output, `${key}-output-${index}`));
    if (call.error) details.append(planningText(call.error));
    parent.append(details);
  }
}

function goalDetails(goal: JobAdminChangeGoal, key: string, timing: Timing): HTMLElement {
  const details = planningDetails(`${goal.title} · ${statuses[goal.status ?? "PENDING"] ?? goal.status}`, key);
  if (goal.started_at) {
    const time = document.createElement("p");
    timing.bind(time, { started_at: goal.started_at, finished_at: goal.finished_at ?? null });
    details.append(time);
  }
  details.append(textDetails("Geplanter Goal-Prompt", goal.prompt, `${key}-prompt`));
  details.append(planningText(`Dateien: ${goal.files.join(", ")}`));
  if (goal.depends_on.length) details.append(planningText(`Abhängigkeiten: ${goal.depends_on.join(", ")}`));
  if (goal.media_ids?.length) details.append(planningText(`Vorbereitete Medien: ${goal.media_ids.join(", ")}`));
  const list = document.createElement("ul");
  for (const criterion of goal.acceptance) {
    const item = document.createElement("li");
    item.textContent = criterion;
    list.append(item);
  }
  details.append(list);
  calls(details, goal.calls ?? [], key, timing);
  if (goal.output) details.append(planningText(goal.output));
  if (goal.error) details.append(planningText(goal.error));
  return details;
}

export function adminChangePhase(value: JobAdminChangePhase, phase: number, timing: Timing): HTMLElement {
  const root = document.createElement("div");
  const key = `admin-change-${phase}`;
  if (phase === 5 && value.admin_instruction != null) {
    const heading = document.createElement("h4");
    heading.textContent = "Admin-Prompt";
    const instruction = planningText(value.admin_instruction);
    instruction.style.whiteSpace = "pre-wrap";
    instruction.style.overflowWrap = "anywhere";
    root.append(heading, instruction);
  }
  if (value.summary) root.append(planningText(value.summary));
  if (value.design) root.append(textDetails("Verbindliche Designvorgaben für Desktop und Mobil", value.design, `${key}-design`));
  calls(root, value.calls ?? [], key, timing);
  for (const medium of value.media_goals ?? []) {
    const details = planningDetails(`Medienauftrag: ${medium.title}`, `${key}-media-${medium.id}`);
    details.append(planningText(`Quelle: ${medium.source ?? "Neugenerierung"} · Ziel: ${medium.target}`));
    details.append(planningText(`Format: ${medium.format} · Seitenverhältnis: ${medium.aspect_ratio}`));
    details.append(textDetails("Vollständiger Medienprompt", medium.prompt, `${key}-media-prompt-${medium.id}`));
    for (const criterion of medium.acceptance) details.append(planningText(`Abnahmekriterium: ${criterion}`));
    root.append(details);
  }
  for (const goal of value.goals ?? []) root.append(goalDetails(goal, `${key}-goal-${goal.id}`, timing));
  if (phase === 4) {
    const heading = document.createElement("h4");
    heading.textContent = "Ist alles umgesetzt?";
    root.append(heading);
    root.append(planningText(value.answer ?? "Noch nicht bewertet."));
    if (value.missing?.length) {
      const heading = document.createElement("h4");
      heading.textContent = "Nicht umgesetzt";
      const list = document.createElement("ul");
      for (const missing of value.missing) {
        const item = document.createElement("li");
        item.textContent = missing;
        list.append(item);
      }
      root.append(heading, list);
    }
    if (value.execution_errors && value.execution_errors !== "[]")
      root.append(textDetails("Probleme des Prüfablaufs", value.execution_errors, `${key}-execution`));
    if (value.diff != null) root.append(textDetails("Tatsächlicher Git-Diff", value.diff, `${key}-diff`));
  }
  return root;
}
