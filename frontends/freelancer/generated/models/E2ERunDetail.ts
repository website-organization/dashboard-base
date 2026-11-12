import type { AdminTestRun } from "./AdminTestRun";
import type { MockRunRecord } from "./MockRunRecord";
import type { E2ERunSummary } from "./E2ERunSummary";
import type { E2ESoftwareVersion } from "./E2ESoftwareVersion";
export interface E2ERunDetail {
  report_url?: string;
  started_at?: string | null;
  software_versions?: Array<E2ESoftwareVersion>;
  summary: E2ERunSummary;
  lead: AdminTestRun | null;
  website: MockRunRecord | null;
}
