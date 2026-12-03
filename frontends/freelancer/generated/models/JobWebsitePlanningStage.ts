import type { JobWebsiteMappedElement } from "./JobWebsiteMappedElement";
import type { JobWebsitePlanningStageDecisionsInner } from "./JobWebsitePlanningStageDecisionsInner";
import type { JobWebsitePlanningPage } from "./JobWebsitePlanningPage";
export interface JobWebsitePlanningStage {
  status: string;
  attempted_response?: string | null;
  validation_errors?: Array<string>;
  decisions: Array<JobWebsitePlanningStageDecisionsInner>;
  pages: Array<JobWebsitePlanningPage>;
  discarded: Array<JobWebsiteMappedElement>;
  findings: Array<string>;
  planned_functions: number;
  total_functions: number;
}
