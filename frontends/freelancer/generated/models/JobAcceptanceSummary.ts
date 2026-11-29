import type { JobAcceptanceSummaryRoundsInner } from "./JobAcceptanceSummaryRoundsInner";
import type { JobAcceptanceSummaryChecksInner } from "./JobAcceptanceSummaryChecksInner";
export interface JobAcceptanceSummary {
  round: number;
  pipeline_status: "RUNNING" | "PASSED" | "BLOCKED";
  blocked_reason: string | null;
  passed: number;
  failed: number;
  pending: number;
  has_plan: boolean;
  version: string;
  checks: Array<JobAcceptanceSummaryChecksInner>;
  rounds: Array<JobAcceptanceSummaryRoundsInner>;
}
