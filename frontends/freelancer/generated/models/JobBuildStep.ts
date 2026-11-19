export interface JobBuildStep {
  id: string;
  label: string;
  status: "PENDING" | "RUNNING" | "PASSED" | "FAILED" | "BLOCKED";
  started_at: string | null;
  updated_at: string | null;
  finished_at: string | null;
  attempts: number;
  completed: number | null;
  total: number | null;
  count_label: string | null;
  reason: string | null;
}
