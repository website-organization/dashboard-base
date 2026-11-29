import type { JobPlanningScope } from "./JobPlanningScope";
export interface JobRebuildPlanning {
  status: string;
  total_pages: number;
  planned_pages: number;
  parallelism: number | null;
  updated_at: string | null;
  shared_files: Array<string>;
  notice: string | null;
  scopes: Array<JobPlanningScope>;
}
