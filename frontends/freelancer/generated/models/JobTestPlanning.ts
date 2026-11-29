import type { JobPlanningScope } from "./JobPlanningScope";
export interface JobTestPlanning {
  total_pages: number;
  planned_pages: number;
  notice: string | null;
  scopes: Array<JobPlanningScope>;
}
