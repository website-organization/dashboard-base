import type { JobAdminChangeGoal } from "./JobAdminChangeGoal";
import type { JobAdminChangeCall } from "./JobAdminChangeCall";
import type { JobAdminChangeMediaGoal } from "./JobAdminChangeMediaGoal";
export interface JobAdminChangePhase {
  admin_instruction?: string | null;
  summary?: string | null;
  design?: string | null;
  media_goals?: Array<JobAdminChangeMediaGoal>;
  rules?: string | null;
  goals?: Array<JobAdminChangeGoal>;
  calls?: Array<JobAdminChangeCall>;
  answer?: "Ja" | "Nein" | null;
  missing?: Array<string>;
  result?: string | null;
  diff?: string | null;
  execution_errors?: string;
}
