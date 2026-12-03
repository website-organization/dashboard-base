import type { jobTimingDisplay } from "./job-timing-display";
import type { JobPlanningScope } from "./generated/models/JobPlanningScope";
import { jobRebuildPlanning } from "./job-rebuild-planning";
import type { JobAcceptanceReport } from "./generated/models/JobAcceptanceReport";
import { jobTestPlanning } from "./job-test-planning";
import { jobAcceptancePlan } from "./job-acceptance-plan";
import { jobCheckOverview } from "./job-check-overview";
import { jobInspectionPages } from "./job-inspection-pages";
import { jobPipelinePhases } from "./job-pipeline-phases";
import { jobPhaseWorkPages } from "./job-phase-work-pages";
import { actionLink } from "./action-link";
import { jobWebsitePlanning } from "./job-website-planning";

export function jobRoundDetails(
  report: JobAcceptanceReport | null,
  originals: (() => Promise<void>) | null,
  timing: ReturnType<typeof jobTimingDisplay>,
  plan: (scope: JobPlanningScope, kind: "rebuild" | "test") => HTMLElement,
  retry?: (index: number, generation: number) => Promise<void>,
): HTMLElement {
  const section = document.createElement("div");
  if (!report?.rounds[0]) {
    section.textContent = "Für diese Schleife liegt noch kein Prüfbericht vor.";
    return section;
  }
  section.append(
    jobPipelinePhases(
      report.rounds[0].phases,
      (index) => {
        const content = document.createElement("div");
        const stages = report.rounds[0].website_planning;
        const hasDesign = Boolean(report.rounds[0].phases["5"]);
        const kind = index === 5 ? "DESIGN" : index === 6 ? "MAPPING" : index === 1 && hasDesign ? "PAGE_PLANS" : null;
        if (kind) content.append(jobWebsitePlanning(stages?.[kind], kind));
        if (index === 0 || index === 2)
          content.append(jobPhaseWorkPages(report.rounds[0].work_pages?.[String(index)] ?? [], report.rounds[0].phases[String(index)], index));
        if (index === 0 && originals) content.append(actionLink("Originalbestand und Befunde", originals));
        if (index === 0 && !originals) {
          const note = document.createElement("p");
          note.textContent = "Arbeitsdateien wurden bereinigt. Verfügbare technische Details bleiben im Verlauf erhalten.";
          content.append(note);
        }
        if (index === 1 && !report.rounds[0].phases["8"]) {
          const technical = document.createElement(hasDesign ? "details" : "div");
          if (hasDesign) {
            technical.dataset.panelKey = "website-original-assignment";
            const title = document.createElement("summary");
            title.textContent = "Technische Zuordnung zum Originalbestand";
            technical.append(title);
          }
          technical.append(jobRebuildPlanning(report.rounds[0].planning ?? null, (scope) => plan(scope, "rebuild")));
          content.append(technical);
        }
        if (index === 3)
          content.append(
            jobTestPlanning(report.rounds[0].test_planning ?? null, (scope) => plan(scope, "test")),
            jobAcceptancePlan(report.plan),
          );
        if (index === 4 && !report.rounds[0].phases["8"])
          content.append(jobInspectionPages(report.plan, report.inspection_pages ?? []), jobCheckOverview(report.checks));
        return content;
      },
      timing,
      report.details_deleted === true,
      report.rounds[0].number,
      retry,
    ),
  );
  return section;
}
