export interface E2EPhaseRecord {
  id: string;
  name: string;
  mode: "REAL" | "PARTIAL_MOCK" | "MOCKED";
  status: "NOT_RUN" | "NOT_RECORDED" | "RUNNING" | "WAITING" | "RETRYING" | "PASSED" | "FAILED" | "CANCELLED";
  started_at: string | null;
  updated_at: string | null;
  completed_at: string | null;
  duration_ms: number | null;
  attempts: number;
  wait_reason: string | null;
  error: string | null;
  retry_count: number;
  last_error: string | null;
  timing_error: string | null;
}
