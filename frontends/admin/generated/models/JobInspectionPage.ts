import type { JobInspectionPageCasesInner } from "./JobInspectionPageCasesInner";
export interface JobInspectionPage {
  source_page: number;
  status: "PENDING" | "RUNNING" | "PASSED" | "FAILED";
  findings: Array<string>;
  cases: Array<JobInspectionPageCasesInner>;
}
