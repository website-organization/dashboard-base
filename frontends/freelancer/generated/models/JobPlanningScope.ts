import type { JobPlanningCall } from "./JobPlanningCall";
import type { JobPlanningScopeBlockersInner } from "./JobPlanningScopeBlockersInner";
export interface JobPlanningScope {
  key: string;
  label: string;
  path: string | null;
  source_url: string | null;
  status: "PENDING" | "RUNNING" | "PLANNED" | "FAILED" | "WAITING" | "BLOCKED" | "PAUSED" | "INTERRUPTED";
  started_at: string | null;
  finished_at: string | null;
  step: string;
  reused: boolean;
  positions: number | null;
  occurrences: number | null;
  blocker_count: number;
  blockers: Array<JobPlanningScopeBlockersInner>;
  error: string | null;
  waiting_for: Array<string>;
  model_calls: Array<JobPlanningCall>;
  corrections: number;
  plan_available: boolean;
}
