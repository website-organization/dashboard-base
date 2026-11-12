import type { AdminTestCase } from "./AdminTestCase";
export interface AdminTestCheck {
  id: string;
  name: string;
  status: "RUNNING" | "PASSED" | "FAILED" | "SKIPPED";
  duration_ms: number | null;
  message: string | null;
  cases?: Array<AdminTestCase>;
}
