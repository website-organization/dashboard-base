export interface AdminTestGroup {
  id: string;
  name: string;
  total: number;
  completed: number;
  status: "QUEUED" | "RUNNING" | "PASSED" | "FAILED" | "CANCELLED";
  duration_ms: number;
}
