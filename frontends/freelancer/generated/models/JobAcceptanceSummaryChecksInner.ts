export interface JobAcceptanceSummaryChecksInner {
  id: string;
  label: string;
  status: "PENDING" | "RUNNING" | "PASSED" | "FAILED" | "BLOCKED";
  findings: number;
  reused: boolean;
  checked_at: string | null;
}
