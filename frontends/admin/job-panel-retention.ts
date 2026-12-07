import type { JobPipelinePhase } from "./generated/models/JobPipelinePhase";
import type { LoadedPhase } from "./job-phase-loader";

type PhasePanel = {
  phase: JobPipelinePhase;
  extra: (index: number) => HTMLElement;
  fetch?: (index: number) => Promise<LoadedPhase>;
  update: (next: PhasePanel) => void;
};
const phases = new WeakMap<HTMLElement, PhasePanel>();

export function registerPhasePanel(element: HTMLElement, panel: PhasePanel): void {
  phases.set(element, panel);
}

export function replacePanelContent(content: HTMLElement, result: HTMLElement): void {
  const opened = new Set(Array.from(content.querySelectorAll<HTMLDetailsElement>("details[data-panel-key][open]"), (item) => item.dataset.panelKey));
  const focused = document.activeElement instanceof HTMLElement && content.contains(document.activeElement) ? document.activeElement : null;
  const dialog = content.closest("dialog");
  const scroll = dialog?.scrollTop;
  const previous = new Map(Array.from(content.querySelectorAll<HTMLElement>("[data-phase-key]"), (item) => [item.dataset.phaseKey, item]));
  for (const candidate of result.querySelectorAll<HTMLElement>("[data-phase-key]")) {
    const retained = previous.get(candidate.dataset.phaseKey);
    const current = retained && phases.get(retained);
    const next = phases.get(candidate);
    if (!retained || !current || !next) continue;
    current.update(next);
    candidate.replaceWith(retained);
  }
  content.replaceChildren(result);
  for (let pass = 0; pass < opened.size; pass++) {
    let changed = false;
    for (const item of content.querySelectorAll<HTMLDetailsElement>("details[data-panel-key]")) {
      if (!opened.has(item.dataset.panelKey) || item.open) continue;
      item.open = true;
      item.dispatchEvent(new Event("toggle"));
      changed = true;
    }
    if (!changed) break;
  }
  if (focused?.isConnected && document.activeElement !== focused) focused.focus({ preventScroll: true });
  if (dialog && scroll !== undefined) dialog.scrollTop = scroll;
}
