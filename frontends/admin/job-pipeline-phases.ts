import type { jobTimingDisplay } from "./job-timing-display";
import type { JobPipelinePhase } from "./generated/models/JobPipelinePhase";
import { cleanupTitle, cleanupWindow } from "./job-technical-cleanup";
import { phaseCopyControls } from "./job-phase-copy";
import { actionLink } from "./action-link";

import { phaseStatuses as labels } from "./job-phase-content";
import { phaseContentLoader, type PhaseFetcher } from "./job-phase-loader";
import { registerPhasePanel } from "./job-panel-retention";

const names = ["Erfassung", "Nachbauplanung", "Umsetzung", "Prüfplanerstellung", "Prüfung"];
export function jobPipelinePhases(
  records: { [key: string]: JobPipelinePhase },
  extra: (index: number) => HTMLElement,
  timingDisplay: ReturnType<typeof jobTimingDisplay>,
  compact = false,
  round?: number,
  retry?: (index: number, generation: number) => Promise<void>,
  singleRun = false,
  loadPhase?: PhaseFetcher,
): HTMLElement {
  const list = document.createElement("ol");
  list.className = "job-phases";
  const independent = singleRun || Boolean(records["8"]);
  const adminChange = Object.values(records).some((phase) => phase.admin_change != null);
  const order = adminChange
    ? records["5"]
      ? [5, 0, 9, 2, 7, 4]
      : [0, 2, 7, 4]
    : singleRun
      ? records["9"]
        ? [0, 5, 6, 9, 2, 7, 4]
        : [0, 5, 6, 2, 7, 4]
      : independent
        ? records["1"]
          ? [0, 5, 6, 1, 2, 7, 4, 8]
          : [0, 5, 6, 2, 7, 4, 8]
        : records["5"] || records["6"]
          ? [0, 5, 6, 1, 2, 3, 4]
          : [0, 1, 2, 3, 4];
  if (!independent && records["7"]) order.splice(order.indexOf(3), 0, 7);
  const activeOrder = independent && !adminChange ? order.filter((index) => index !== 4 && index !== 8) : order;
  for (const [position, index] of activeOrder.entries()) {
    const name = records[String(index)]?.label ?? (index === 7 ? "Technische Bereinigung" : names[index]) ?? "Planung";
    const phase: JobPipelinePhase = records[String(index)] ?? {
      label: name,
      status: "PENDING",
      started_at: null,
      finished_at: null,
      reused: false,
      actions: [],
    };
    const item = document.createElement("li");
    item.dataset.phaseKey = `phase-${index}`;
    item.dataset.status = phase.status;
    const details = document.createElement("details");
    details.dataset.panelKey = `phase-${index}`;
    const title = document.createElement("summary");
    const label = document.createElement("strong");
    label.textContent = index === 7 ? cleanupTitle(phase) : `${name} · ${labels[phase.status]}${phase.reused ? " · Übernommen" : ""}`;
    const timing = document.createElement("span");
    timing.className = "job-phase-timing";
    timingDisplay.bind(timing, { ...(index === 7 ? cleanupWindow(phase) : phase), phase_index: index, phase_round: round });
    const loader = compact ? undefined : phaseContentLoader(details, phase, index, extra, independent, timingDisplay, loadPhase);
    title.append(label, timing, phaseCopyControls(details, name, position + 1, round, loader?.load, loader?.report));
    let current = phase;
    let retryButton: HTMLButtonElement | undefined;
    if (retry && !compact) {
      const button = actionLink("Erneut versuchen", () => retry(index, current.retry_generation ?? 0));
      retryButton = button;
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
    const retained: Parameters<typeof registerPhasePanel>[1] = {
      phase,
      extra,
      fetch: loadPhase,
      update(next: { phase: JobPipelinePhase; extra: typeof extra; fetch?: typeof loadPhase }): void {
        const same = JSON.stringify(retained.phase) === JSON.stringify(next.phase);
        retained.phase = next.phase;
        retained.extra = next.extra;
        retained.fetch = next.fetch;
        if (same && next.phase.status !== "RUNNING") return;
        current = next.phase;
        item.dataset.status = current.status;
        label.textContent =
          index === 7 ? cleanupTitle(current) : `${current.label} · ${labels[current.status]}${current.reused ? " · Übernommen" : ""}`;
        timingDisplay.bind(timing, { ...(index === 7 ? cleanupWindow(current) : current), phase_index: index, phase_round: round });
        if (retryButton) retryButton.disabled = current.can_retry !== true;
        loader?.update(current, next.extra, next.fetch);
      },
    };
    registerPhasePanel(item, retained);
    item.append(details);
    list.append(item);
  }
  return list;
}
