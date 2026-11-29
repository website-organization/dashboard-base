export interface JobPlanningCall {
  number: number;
  kind: "DRAFT" | "CORRECTION";
  status: "RUNNING" | "COMPLETED" | "FAILED" | "INTERRUPTED";
  started_at: string | null;
  finished_at: string | null;
  error: string | null;
  feedback: string | null;
  model: string;
  effort: string;
}
