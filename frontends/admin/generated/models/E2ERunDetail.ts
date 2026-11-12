import type { AdminTestRun } from "./AdminTestRun";
import type { MockRunRecord } from "./MockRunRecord";
import type { E2ERunSummary } from "./E2ERunSummary";
export interface E2ERunDetail {
  summary: E2ERunSummary;
  lead: AdminTestRun | null;
  website: MockRunRecord | null;
}
