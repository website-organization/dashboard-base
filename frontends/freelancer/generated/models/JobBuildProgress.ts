import type { JobBuildStep } from "./JobBuildStep";
export interface JobBuildProgress {
  steps: Array<JobBuildStep>;
  has_recorded_history: boolean;
}
