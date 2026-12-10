import type { JobPlanningApi } from "./generated/apis/JobPlanningApi";
import type { JobPlanningScope } from "./generated/models/JobPlanningScope";
import { planningDocument } from "./job-planning-document";
import type { JobsApi } from "./generated/apis/JobsApi";
import type { JobControlsApi } from "./generated/apis/JobControlsApi";
import type { JobAcceptanceSummary } from "./generated/models/JobAcceptanceSummary";
import { jobLazyDetails } from "./job-lazy-details";
import { jobRoundDetails } from "./job-round-details";
import { jobTimingDisplay } from "./job-timing-display";
import { jobRoundLabel } from "./job-round-label";

export function jobAcceptanceReport(
  api: JobsApi,
  identifier: number,
  originals: () => Promise<void>,
  planning: JobPlanningApi,
  controls?: JobControlsApi,
) {
  const element = document.createElement("details");
  element.className = "job-build-progress job-inspection";
  const title = document.createElement("summary");
  title.textContent = "Übersicht";
  const rounds = document.createElement("div");
  rounds.className = "job-rounds";
  const note = document.createElement("p");
  element.append(title, note, rounds);
  const timing = jobTimingDisplay(api, identifier, element, async () => {
    const details = await api.getJobDetails({ jobId: identifier, compact: true });
    update(details.acceptance_summary, details.job.data_cleaned === true, details.job.reports_deleted);
  });
  let cleaned = false;
  const planPanels = new Map<string, ReturnType<typeof jobLazyDetails>>();
  function planPanel(number: number, scope: JobPlanningScope, kind: "rebuild" | "test"): HTMLElement {
    const key = `${kind}:${number}:${scope.key}`;
    const label = kind === "test" ? "Prüfplaninhalt und einzelne Prüfschritte" : "Planinhalt";
    let panel = planPanels.get(key);
    if (!panel) {
      panel = jobLazyDetails(label, async () => {
        const request = { jobId: identifier, roundNumber: number, scopeId: scope.key };
        const response = kind === "test" ? await planning.getJobTestScopePlan(request) : await planning.getJobScopePlan(request);
        return planningDocument(response.content, `plan-${key}`);
      });
      panel.element.dataset.panelKey = `${kind}-planning-${scope.key}-plan`;
      planPanels.set(key, panel);
    }
    panel.update(label, scope.finished_at ?? scope.status);
    return panel.element;
  }
  const panels = new Map<number, ReturnType<typeof jobLazyDetails>>();
  function update(summary: JobAcceptanceSummary | null | undefined, dataCleaned = false, reportsDeleted = false): void {
    cleaned = dataCleaned;
    if (reportsDeleted) planPanels.clear();
    note.textContent = [summary?.blocked_reason, reportsDeleted ? "Detailberichte gelöscht. Nur Zeiten und Status der Phasen bleiben erhalten." : ""]
      .filter(Boolean)
      .join(" ");
    note.hidden = !note.textContent;
    if (!summary) {
      note.hidden = false;
      note.textContent = reportsDeleted
        ? "Die Detailberichte dieses Auftrags wurden gelöscht."
        : "Für diesen Auftrag sind keine Phasenberichte überliefert.";
      rounds.replaceChildren();
      panels.clear();
      planPanels.clear();
      return;
    }
    const rows: HTMLElement[] = [];
    const singleRun = summary.single_run === true;
    if (singleRun && summary.rounds[0])
      timing.bind(title, { ...summary.rounds[0], aggregate_phases: true, phase_round: summary.round }, "Übersicht · ");
    else title.textContent = "Übersicht";
    for (const round of [...summary.rounds].sort((left, right) => left.number - right.number)) {
      let panel = panels.get(round.number);
      if (!panel) {
        panel = jobLazyDetails("", async () => {
          const report = await planning.getJobAcceptanceReport({ jobId: identifier, round: round.number, compact: true });
          const retry =
            controls && !cleaned
              ? async (index: number, generation: number): Promise<void> => {
                  const phase = ([0, 5, 6, 9, 2, 7, 4, 8] as const).find((value) => value === index);
                  if (phase === undefined) throw new Error("Unbekannte Phase");
                  await controls.retryJobPhase({
                    jobId: identifier,
                    number: round.number,
                    phase,
                    jobPhaseRetryRequest: { retry_generation: generation },
                  });
                  const latest = await api.getJobDetails({ jobId: identifier, compact: true });
                  update(latest.acceptance_summary, latest.job.data_cleaned === true, latest.job.reports_deleted);
                }
              : undefined;
          return jobRoundDetails(
            report,
            cleaned ? null : originals,
            timing,
            (scope, kind) => planPanel(round.number, scope, kind),
            retry,
            async (phase, capturePage, complete = false) => {
              const selected = ([0, 1, 2, 3, 4, 5, 6, 7, 8, 9] as const).find((value) => value === phase);
              if (selected === undefined) throw new Error("Unbekannte Phase");
              return planning.getJobAcceptanceReport({
                jobId: identifier,
                round: round.number,
                phase: selected,
                captureSummary: !complete && selected === 0 && capturePage === undefined,
                capturePage,
              });
            },
          );
        });
        panels.set(round.number, panel);
      }
      panel.element.dataset.status = round.status;
      const revision = summary.version.startsWith("archived:") ? `:${summary.version}` : "";
      panel.element.open = singleRun ? element.open : panel.element.open;
      const heading = panel.element.querySelector("summary");
      if (heading) heading.hidden = singleRun;
      panel.update(singleRun ? "" : jobRoundLabel(round), `${round.finished_at ?? summary.version}${revision}`);
      if (heading && !singleRun) timing.bind(heading, { ...round, aggregate_phases: true, phase_round: round.number }, `${jobRoundLabel(round)} · `);
      rows.push(panel.element);
    }
    if (rounds.children.length !== rows.length || rows.some((row, index) => rounds.children[index] !== row)) rounds.replaceChildren(...rows);
    timing.tick();
  }
  element.addEventListener("toggle", () => {
    for (const panel of panels.values()) {
      if (panel.element.querySelector("summary")?.hidden) {
        panel.element.open = element.open;
        panel.element.dispatchEvent(new Event("toggle"));
      }
    }
  });
  note.setAttribute("role", "status");
  note.textContent = "Phasenübersicht wird geladen …";
  return { element, update };
}
