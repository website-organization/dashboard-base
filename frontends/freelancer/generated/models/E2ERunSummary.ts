export interface E2ERunSummary {
  id: string;
  scenario: "website-flow" | "lead-flow";
  status: "QUEUED" | "RUNNING" | "RESETTING" | "CANCELLING" | "PASSED" | "FAILED" | "CANCELLED";
  requested_at: string;
  completed_at: string | null;
}
