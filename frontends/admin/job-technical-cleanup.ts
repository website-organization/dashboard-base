import type { JobPipelineAction } from "./generated/models/JobPipelineAction";
import type { JobPipelinePhase } from "./generated/models/JobPipelinePhase";
import type { jobTimingDisplay } from "./job-timing-display";
import { technicalEvidence } from "./job-technical-evidence";
import { cleanupCorrectionReport } from "./job-cleanup-findings";

const statuses = {
  RUNNING: "läuft",
  COMPLETED: "abgeschlossen",
  PASSED: "bestanden",
  FAILED: "Befunde vorhanden",
  BLOCKED: "unterbrochen",
  NOT_CHECKABLE: "nicht überprüfbar",
  REUSED: "übernommen",
};
const tools: Record<string, string> = {
  lint: "Lint",
  typescript: "TypeScript",
  formatting: "Formatierung",
  bounds: "Dateigrenzen",
  auto: "Automatische Korrektur",
  model: "Codekorrektur durch Modell",
  format: "Abschließende automatische Formatierung",
  "remaining:lint": "Lint nach automatischem Fix",
  "remaining:typescript": "TypeScript nach automatischem Fix",
  "remaining:formatting": "Formatierung nach automatischem Fix",
  "remaining:bounds": "Dateigrenzen nach automatischem Fix",
};

function loops(phase: JobPipelinePhase): number[] {
  return phase.actions
    .filter((action) => /^technical:\d+:round$/.test(action.name))
    .map((action) => Number(action.name.split(":")[1]))
    .sort((left, right) => left - right);
}

export function cleanupWindow(phase: JobPipelinePhase, action?: JobPipelineAction) {
  const name = action?.name ?? "technical:0:phase";
  const recorded = phase.actions.some((entry) => entry.name === name);
  return { ...(action ?? phase), activities: recorded ? phase.actions.filter((entry) => entry.name.startsWith(`${name}:active:`)) : null };
}

export function cleanupTitle(phase: JobPipelinePhase): string {
  const number = loops(phase).at(-1);
  if (!number) return `${phase.label} · ${phase.status === "PENDING" ? "Ausstehend" : "Vorbereitung"}`;
  const prefix = `technical:${number}:`;
  const correction = phase.actions.find((action) => action.name === `${prefix}correct`);
  const check = phase.actions.find((action) => action.name === `${prefix}check`);
  const correcting = correction && correction.reason !== "Nicht erforderlich";
  const current = correcting ? correction : check;
  const activity = correcting ? "Korrektur" : "Prüfung";
  if (phase.status === "BLOCKED" && current?.status === "PASSED") {
    const state = phase.reason?.includes("Freigabe") ? "Freigabe ungültig" : "Abschluss unterbrochen";
    return `${phase.label} · Subschleife ${number} · ${state}`;
  }
  return `${phase.label} · Subschleife ${number} · ${activity} ${current ? statuses[current.status] : "ausstehend"}`;
}

export function technicalCleanup(phase: JobPipelinePhase, timing: ReturnType<typeof jobTimingDisplay>): HTMLElement {
  const root = document.createElement("div");
  if (phase.reason) {
    const reason = document.createElement("p");
    reason.textContent = phase.reason;
    root.append(reason);
  }
  const previous = phase.actions.find((action) => action.name === "technical:previous-findings");
  if (previous) {
    const heading = document.createElement("h5");
    heading.textContent = "Frühere technische Befunde";
    root.append(heading, technicalEvidence(previous));
  }
  for (const number of loops(phase)) {
    const prefix = `technical:${number}:`;
    const round = phase.actions.find((action) => action.name === `${prefix}round`);
    if (!round) continue;
    const details = document.createElement("details");
    details.className = "job-cleanup-loop";
    details.dataset.panelKey = `cleanup-loop-${number}`;
    const summary = document.createElement("summary");
    summary.textContent = `Subschleife ${number} · ${statuses[round.status]}`;
    const clock = document.createElement("span");
    clock.className = "job-phase-timing";
    timing.bind(clock, cleanupWindow(phase, round));
    summary.append(clock);
    details.append(summary);
    for (const [step, label] of [
      ["check", "Prüfung"],
      ["correct", "Korrektur"],
    ]) {
      const name = `${prefix}${step}`;
      const action = phase.actions.find((entry) => entry.name === name);
      const panel = document.createElement("details");
      panel.className = "job-cleanup-step";
      panel.dataset.panelKey = `cleanup-${number}-${step}`;
      const title = document.createElement("summary");
      const skipped = action?.reason === "Nicht erforderlich";
      title.textContent = `${label} · ${skipped ? "Nicht erforderlich" : action ? statuses[action.status] : "Ausstehend"}`;
      if (action?.started_at && !skipped) {
        const time = document.createElement("span");
        time.className = "job-phase-timing";
        timing.bind(time, cleanupWindow(phase, action));
        title.append(time);
      }
      panel.append(title);
      if (action?.reason) {
        const reason = document.createElement("p");
        reason.textContent = action.reason;
        panel.append(reason);
      }
      const children =
        step === "check"
          ? ["lint", "typescript", "formatting", "bounds"]
          : ["auto", "remaining:lint", "remaining:typescript", "remaining:formatting", "remaining:bounds", "model", "format"];
      for (const childName of children) {
        const child = phase.actions.find((entry) => entry.name === `${name}:${childName}`);
        if (!child && step !== "check") continue;
        const heading = document.createElement("h5");
        const status = child?.reason === "Nicht erforderlich" ? "Nicht erforderlich" : child ? statuses[child.status] : "Ausstehend";
        heading.textContent = `${tools[childName]} · ${status}`;
        panel.append(heading);
        if (child) panel.append(technicalEvidence(child));
      }
      if (step === "correct" && action && !skipped) {
        const findings = document.createElement("details");
        const heading = document.createElement("summary");
        heading.textContent = "Bearbeitete Befunde";
        findings.dataset.panelKey = `cleanup-${number}-findings`;
        findings.append(heading);
        for (const entry of phase.actions.filter((item) => item.name.startsWith(`${prefix}check:`) && item.status === "FAILED")) {
          findings.append(technicalEvidence(entry));
        }
        panel.append(cleanupCorrectionReport(phase, number), findings);
      }
      details.append(panel);
    }
    root.append(details);
  }
  return root;
}
