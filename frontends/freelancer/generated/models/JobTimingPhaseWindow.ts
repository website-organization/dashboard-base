import type { JobPhaseTimeWindow } from "./JobPhaseTimeWindow";
import type { JobPipelineAction } from "./JobPipelineAction";
export interface JobTimingPhaseWindow {
  round: number;
  phase: number;
  started_at: string | null;
  finished_at: string | null;
  retry_generation?: number;
  previous_windows: Array<JobPhaseTimeWindow>;
  activities?: Array<JobPipelineAction> | null;
}
