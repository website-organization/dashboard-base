import type { AdminTestScreenshot } from "./AdminTestScreenshot";
import type { AdminTestGroup } from "./AdminTestGroup";
import type { AdminTestCheck } from "./AdminTestCheck";
export interface AdminTestRun {
  id: number;
  suite: "unit" | "lead-flow";
  status: "PENDING" | "QUEUED" | "RUNNING" | "CANCELLING" | "CANCELLED" | "PASSED" | "FAILED";
  requested_at: string;
  completed_at: string | null;
  error: string | null;
  total: number;
  screenshots: Array<AdminTestScreenshot>;
  checks: Array<AdminTestCheck>;
  groups?: Array<AdminTestGroup>;
}
