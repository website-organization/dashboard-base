import type { E2ERunSummary } from "./E2ERunSummary";
import type { E2ESequenceResult } from "./E2ESequenceResult";
export interface E2ESequence {
  id: number;
  status: "QUEUED" | "RUNNING" | "WAITING" | "CLEANING" | "CANCELLING" | "PASSED" | "FAILED" | "CANCELLED";
  requested_at: string;
  completed_at: string | null;
  test_ids: Array<string>;
  results: Array<E2ESequenceResult>;
  current_run: E2ERunSummary | null;
  wait_reason: string | null;
  error: string | null;
}
