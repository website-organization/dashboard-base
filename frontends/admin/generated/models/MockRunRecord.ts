import type { MockRunSiteRecord } from "./MockRunSiteRecord";
import type { E2EPhaseRecord } from "./E2EPhaseRecord";
import type { JobLogRecord } from "./JobLogRecord";
export interface MockRunRecord {
  id: string;
  status: "QUEUED" | "RUNNING" | "RESETTING" | "PASSED" | "FAILED";
  stage: string;
  error: string | null;
  reset_error: string | null;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
  cleanup_step?: E2EPhaseRecord | null;
  logs?: Array<JobLogRecord>;
  logs_truncated?: boolean;
  cases: Array<MockRunSiteRecord>;
}
