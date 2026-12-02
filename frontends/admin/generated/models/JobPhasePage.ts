import type { JobWebsitePlanningStageDecisionsInner } from "./JobWebsitePlanningStageDecisionsInner";
export interface JobPhasePage {
  key: string;
  label: string;
  original_url: string | null;
  path: string | null;
  status: "PENDING" | "RUNNING" | "COMPLETED" | "FAILED" | "UNKNOWN";
  ready: boolean;
  details: Array<JobWebsitePlanningStageDecisionsInner>;
  files: Array<string>;
  findings: Array<string>;
}
