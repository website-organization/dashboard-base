import type { JobAcceptanceCheckFindingsInner } from "./JobAcceptanceCheckFindingsInner";
export interface JobAcceptanceCheck {
  id: string;
  label: string;
  method: string;
  status: "PENDING" | "RUNNING" | "PASSED" | "FAILED" | "BLOCKED";
  expected: string;
  waiting_for: Array<string>;
  findings: Array<JobAcceptanceCheckFindingsInner>;
  reused: boolean;
  evidence: string;
  checked_at: string | null;
}
