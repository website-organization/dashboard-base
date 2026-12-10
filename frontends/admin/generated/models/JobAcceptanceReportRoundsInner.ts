import type { JobPhasePage } from "./JobPhasePage";
import type { JobInspectionPage } from "./JobInspectionPage";
import type { JobAcceptancePlan } from "./JobAcceptancePlan";
import type { JobWebsitePlanningStage } from "./JobWebsitePlanningStage";
import type { JobTestPlanning } from "./JobTestPlanning";
import type { JobPipelinePhase } from "./JobPipelinePhase";
import type { JobAcceptanceCheck } from "./JobAcceptanceCheck";
import type { JobCaptureProgress } from "./JobCaptureProgress";
import type { JobRebuildPlanning } from "./JobRebuildPlanning";
export interface JobAcceptanceReportRoundsInner {
  capture_progress?: JobCaptureProgress | null;
  website_planning?: { [key: string]: JobWebsitePlanningStage };
  work_pages?: { [key: string]: Array<JobPhasePage> };
  inspection_pages?: Array<JobInspectionPage>;
  test_planning?: JobTestPlanning | null;
  planning?: JobRebuildPlanning | null;
  plan?: JobAcceptancePlan | null;
  number: number;
  started_at: string;
  finished_at?: string;
  checks?: Array<JobAcceptanceCheck>;
  phases: { [key: string]: JobPipelinePhase };
}
