import type { JobAcceptancePlanPagesInnerCasesInner } from "./JobAcceptancePlanPagesInnerCasesInner";
export interface JobAcceptancePlanPagesInner {
  source_page: number;
  original_url: string;
  path: string;
  language: string | null;
  viewports: Array<number>;
  cases: Array<JobAcceptancePlanPagesInnerCasesInner>;
}
