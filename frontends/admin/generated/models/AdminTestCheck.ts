export interface AdminTestCheck {
  id: string;
  name: string;
  status: "RUNNING" | "PASSED" | "FAILED";
  duration_ms: number | null;
  message: string | null;
}
