export interface JobAcceptanceSummaryRoundsInner {
  number: number;
  started_at?: string | null;
  status: "PENDING" | "RUNNING" | "PASSED" | "COMPLETED" | "FAILED" | "BLOCKED" | "UNKNOWN";
  finished_at: string | null;
}
