import type { JobAttempt } from "./JobAttempt";
import type { JobRecord } from "./JobRecord";
import type { JobAcceptanceSummary } from "./JobAcceptanceSummary";
import type { JobLogRecord } from "./JobLogRecord";
import type { JobAcceptanceReport } from "./JobAcceptanceReport";
import type { JobBuildProgress } from "./JobBuildProgress";
export interface JobDetails {
  acceptance_summary?: JobAcceptanceSummary | null;
  acceptance_report: JobAcceptanceReport | null;
  build_progress: JobBuildProgress;
  job: JobRecord;
  attempts: Array<JobAttempt>;
  workflow: Array<JobRecord>;
  logs: Array<JobLogRecord>;
}
