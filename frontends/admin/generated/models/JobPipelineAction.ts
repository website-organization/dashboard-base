export interface JobPipelineAction {
  name: string;
  status: "RUNNING" | "COMPLETED" | "PASSED" | "FAILED" | "REUSED" | "BLOCKED" | "NOT_CHECKABLE";
  reused: boolean;
  started_at?: string | null;
  finished_at?: string | null;
  reason?: string | null;
}
