export interface JobAcceptanceSummaryRoundsInner {
  number: number;
  status: "PENDING" | "RUNNING" | "PASSED" | "FAILED" | "BLOCKED" | "UNKNOWN";
  finished_at: string | null;
}
