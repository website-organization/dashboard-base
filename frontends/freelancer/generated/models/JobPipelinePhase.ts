import type { JobAdminChangePhase } from "./JobAdminChangePhase";
import type { JobPhaseTimeWindow } from "./JobPhaseTimeWindow";
import type { JobMediaPreparation } from "./JobMediaPreparation";
import type { JobPipelineAction } from "./JobPipelineAction";
export interface JobPipelinePhase {
  admin_change?: JobAdminChangePhase | null;
  agent_instructions?: string | null;
  media_preparation?: Array<JobMediaPreparation>;
  can_retry?: boolean;
  retry_generation?: number;
  previous_windows?: Array<JobPhaseTimeWindow>;
  label: string;
  status: "PENDING" | "RUNNING" | "PASSED" | "COMPLETED" | "FAILED" | "BLOCKED" | "UNKNOWN";
  started_at: string | null;
  finished_at: string | null;
  reused: boolean;
  reason?: string | null;
  findings?: string;
  actions: Array<JobPipelineAction>;
}
