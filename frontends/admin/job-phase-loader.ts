import type { JobPipelinePhase } from "./generated/models/JobPipelinePhase";
import type { jobTimingDisplay } from "./job-timing-display";
import { jobPhaseContent } from "./job-phase-content";
import { replacePanelContent } from "./job-panel-retention";
import { detachedPhaseReport } from "./job-phase-report";

export type LoadedPhase = { phase: JobPipelinePhase; extra: HTMLElement };
export type PhaseFetcher = (index: number, complete?: boolean) => Promise<LoadedPhase>;

export function phaseContentLoader(
  details: HTMLDetailsElement,
  phase: JobPipelinePhase,
  index: number,
  extra: (index: number) => HTMLElement,
  independent: boolean,
  timing: ReturnType<typeof jobTimingDisplay>,
  fetch?: PhaseFetcher,
) {
  let version = 0;
  let loaded = -1;
  let pending: Promise<void> | undefined;
  const content = document.createElement("div");
  const status = document.createElement("p");
  status.setAttribute("role", "status");
  async function render(): Promise<void> {
    const requested = version;
    const generation = phase.retry_generation;
    if (!content.isConnected) details.append(content);
    if (!content.childNodes.length) {
      status.textContent = "Phasendetails werden geladen …";
      content.append(status);
    }
    try {
      const current = fetch ? await fetch(index) : { phase, extra: extra(index) };
      if (generation !== phase.retry_generation) return;
      replacePanelContent(content, jobPhaseContent(current.phase, index, current.extra, independent, timing));
      loaded = requested;
      status.remove();
      timing.tick();
    } catch (error) {
      if (requested !== version) return;
      status.textContent = "Phasendetails konnten nicht geladen werden. Zum erneuten Laden schließen und öffnen.";
      content.append(status);
      throw error;
    }
  }
  function load(): Promise<void> {
    if (loaded === version) return Promise.resolve();
    if (!pending) {
      const requested = version;
      pending = render().finally(() => {
        pending = undefined;
        if (requested !== version && details.open && details.isConnected) void load().catch(() => undefined);
      });
    }
    return pending;
  }
  function update(next: JobPipelinePhase, nextExtra: typeof extra, nextFetch: typeof fetch): void {
    phase = next;
    extra = nextExtra;
    fetch = nextFetch;
    version++;
    if (details.open && details.isConnected) void load().catch(() => undefined);
  }
  details.addEventListener("toggle", () => {
    if (details.open) void load().catch(() => undefined);
  });
  async function report(): Promise<string> {
    const current = fetch ? await fetch(index, true) : { phase, extra: extra(index) };
    return detachedPhaseReport(details, jobPhaseContent(current.phase, index, current.extra, independent, timing));
  }
  return { load, update, report };
}
