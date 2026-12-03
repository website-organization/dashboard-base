import type { JobPhaseTimeWindow } from "./JobPhaseTimeWindow";
import type { JobPipelineAction } from "./JobPipelineAction";
export interface JobPipelinePhase {
  can_retry?: boolean;
  retry_generation?: number;
  previous_windows?: Array<JobPhaseTimeWindow>;
  label: string;
  status: "PENDING" | "RUNNING" | "PASSED" | "FAILED" | "BLOCKED" | "UNKNOWN";
  started_at: string | null;
  finished_at: string | null;
  reused: boolean;
  reason?: string | null;
  findings?: string;
  actions: Array<JobPipelineAction>;
}
