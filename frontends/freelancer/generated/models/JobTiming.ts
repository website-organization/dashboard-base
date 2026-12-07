import type { JobTimingPhaseWindow } from "./JobTimingPhaseWindow";
import type { JobTimingInterval } from "./JobTimingInterval";
export interface JobTiming {
  phase_windows?: Array<JobTimingPhaseWindow> | null;
  observed_at: string;
  tracked_from: string | null;
  online: Array<JobTimingInterval>;
  paused: Array<JobTimingInterval>;
}
