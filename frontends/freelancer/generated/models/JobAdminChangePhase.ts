import type { JobAdminChangeGoal } from "./JobAdminChangeGoal";
import type { JobAdminChangeCall } from "./JobAdminChangeCall";
export interface JobAdminChangePhase {
  summary?: string | null;
  rules?: string | null;
  goals?: Array<JobAdminChangeGoal>;
  calls?: Array<JobAdminChangeCall>;
  answer?: "Ja" | "Nein" | null;
  missing?: Array<string>;
  result?: string | null;
  diff?: string | null;
  execution_errors?: string;
}
