import type { JobPipelineAction } from "./JobPipelineAction";
export interface JobPhaseTimeWindow {
  started_at: string;
  finished_at: string;
  activities?: Array<JobPipelineAction>;
}
