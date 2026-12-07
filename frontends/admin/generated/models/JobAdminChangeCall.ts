export interface JobAdminChangeCall {
  prompt: string;
  output?: string | null;
  status: "RUNNING" | "COMPLETED" | "FAILED";
  started_at: string;
  finished_at?: string | null;
  error?: string | null;
}
