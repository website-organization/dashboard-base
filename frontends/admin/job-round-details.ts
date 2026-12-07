import type { jobTimingDisplay } from "./job-timing-display";
import type { JobPlanningScope } from "./generated/models/JobPlanningScope";
import type { JobAcceptanceReport } from "./generated/models/JobAcceptanceReport";
import { jobPipelinePhases } from "./job-pipeline-phases";
import { jobPhaseExtra } from "./job-phase-extra";

export function jobRoundDetails(
  report: JobAcceptanceReport | null,
  originals: (() => Promise<void>) | null,
  timing: ReturnType<typeof jobTimingDisplay>,
  plan: (scope: JobPlanningScope, kind: "rebuild" | "test") => HTMLElement,
  retry?: (index: number, generation: number) => Promise<void>,
  loadPhase?: (index: number) => Promise<JobAcceptanceReport | null>,
): HTMLElement {
  const section = document.createElement("div");
  if (!report?.rounds[0]) {
    section.textContent = "Für diesen Durchlauf liegt noch kein Prüfbericht vor.";
    return section;
  }
  section.append(
    jobPipelinePhases(
      report.rounds[0].phases,
      (index) => jobPhaseExtra(report, index, originals, timing, plan),
      timing,
      report.details_deleted === true,
      report.single_run ? undefined : report.rounds[0].number,
      retry,
      report.single_run === true,
      loadPhase
        ? async (index) => {
            const loaded = await loadPhase(index);
            const phase = loaded?.rounds[0]?.phases[String(index)];
            if (!loaded || !phase) throw new Error("Phasendaten fehlen.");
            const context = {
              ...loaded,
              rounds: loaded.rounds.map((round) => ({ ...round, phases: { ...report.rounds[0].phases, ...round.phases } })),
            };
            return { phase, extra: jobPhaseExtra(context, index, originals, timing, plan) };
          }
        : undefined,
    ),
  );
  return section;
}
