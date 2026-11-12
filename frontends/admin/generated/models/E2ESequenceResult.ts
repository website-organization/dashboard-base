export interface E2ESequenceResult {
  scenario: string;
  run_id: string | null;
  status: "PASSED" | "FAILED" | "CANCELLED" | "SKIPPED";
  completed_at: string | null;
}
