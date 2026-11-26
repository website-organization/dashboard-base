import type { JobAcceptancePlanPagesInner } from "./JobAcceptancePlanPagesInner";
export interface JobAcceptancePlan {
  complete: boolean;
  original_sha256: string | null;
  website_sha256: string | null;
  pages: Array<JobAcceptancePlanPagesInner>;
}
