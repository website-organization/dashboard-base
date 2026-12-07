import type { JobInspectionPage } from "./JobInspectionPage";
import type { JobAcceptancePlan } from "./JobAcceptancePlan";
import type { JobAcceptanceCheck } from "./JobAcceptanceCheck";
import type { JobAcceptanceReportRoundsInner } from "./JobAcceptanceReportRoundsInner";
export interface JobAcceptanceReport {
  single_run?: boolean;
  details_deleted?: boolean;
  inspection_pages?: Array<JobInspectionPage>;
  plan: JobAcceptancePlan | null;
  pipeline_status: "RUNNING" | "PASSED" | "COMPLETED" | "FAILED" | "BLOCKED";
  blocked_reason: string | null;
  rounds: Array<JobAcceptanceReportRoundsInner>;
  status: "PENDING" | "PASSED" | "FAILED";
  round: number;
  commit: string | null;
  checks: Array<JobAcceptanceCheck>;
}
