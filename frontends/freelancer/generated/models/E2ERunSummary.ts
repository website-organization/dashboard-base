import type { E2ERunProgress } from "./E2ERunProgress";
export interface E2ERunSummary {
  id: string;
  scenario: "website-flow" | "lead-flow" | "website-preview-flow" | "website-update-flow";
  status: "QUEUED" | "RUNNING" | "RESETTING" | "CANCELLING" | "PASSED" | "FAILED" | "CANCELLED";
  requested_at: string;
  completed_at: string | null;
  progress?: E2ERunProgress | null;
}
