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
  loadPhase?: (index: number, capturePage?: number, complete?: boolean) => Promise<JobAcceptanceReport | null>,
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
        ? async (index, complete = false) => {
            const loaded = await loadPhase(index, undefined, complete);
            const phase = loaded?.rounds[0]?.phases[String(index)];
            if (!loaded || !phase) throw new Error("Phasendaten fehlen.");
            const context = {
              ...loaded,
              rounds: loaded.rounds.map((round) => ({ ...round, phases: { ...report.rounds[0].phases, ...round.phases } })),
            };
            const loadCapture =
              index === 0 && !complete
                ? async (key: string) => {
                    const details = await loadPhase(0, Number(key));
                    const page = details?.rounds[0]?.work_pages?.["0"]?.find((entry) => entry.key === key);
                    if (!page) throw new Error("Unterseitendetails fehlen.");
                    const expected = context.rounds[0].work_pages?.["0"]?.find((entry) => entry.key === key);
                    if (expected?.original_url !== page.original_url) throw new Error("Die Unterseitenliste wurde inzwischen aktualisiert.");
                    return page;
                  }
                : undefined;
            return { phase, extra: jobPhaseExtra(context, index, originals, timing, plan, loadCapture) };
          }
        : undefined,
    ),
  );
  return section;
}
