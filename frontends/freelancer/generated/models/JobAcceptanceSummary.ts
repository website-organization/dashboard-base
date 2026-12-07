import type { JobAcceptanceSummaryRoundsInner } from "./JobAcceptanceSummaryRoundsInner";
import type { JobAcceptanceSummaryChecksInner } from "./JobAcceptanceSummaryChecksInner";
export interface JobAcceptanceSummary {
  single_run?: boolean;
  round: number;
  pipeline_status: "RUNNING" | "PASSED" | "COMPLETED" | "FAILED" | "BLOCKED";
  blocked_reason: string | null;
  passed: number;
  failed: number;
  pending: number;
  has_plan: boolean;
  version: string;
  checks: Array<JobAcceptanceSummaryChecksInner>;
  rounds: Array<JobAcceptanceSummaryRoundsInner>;
}
