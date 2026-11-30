import type { JobTimingInterval } from "./JobTimingInterval";
export interface JobTiming {
  observed_at: string;
  tracked_from: string | null;
  online: Array<JobTimingInterval>;
  paused: Array<JobTimingInterval>;
}
