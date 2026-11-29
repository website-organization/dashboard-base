import type { JobPipelineAction } from "./JobPipelineAction";
export interface JobPipelinePhase {
  label: string;
  status: "PENDING" | "RUNNING" | "PASSED" | "FAILED" | "BLOCKED" | "UNKNOWN";
  started_at: string | null;
  finished_at: string | null;
  reused: boolean;
  reason?: string | null;
  findings?: string;
  actions: Array<JobPipelineAction>;
}
