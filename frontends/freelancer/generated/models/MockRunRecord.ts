import type { MockRunSiteRecord } from "./MockRunSiteRecord";
export interface MockRunRecord {
  id: string;
  status: "QUEUED" | "RUNNING" | "RESETTING" | "PASSED" | "FAILED";
  stage: string;
  error: string | null;
  reset_error: string | null;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
  cases: Array<MockRunSiteRecord>;
}
