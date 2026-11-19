import type { JobAttempt } from "./JobAttempt";
import type { JobRecord } from "./JobRecord";
import type { JobLogRecord } from "./JobLogRecord";
import type { JobBuildProgress } from "./JobBuildProgress";
export interface JobDetails {
  build_progress: JobBuildProgress;
  job: JobRecord;
  attempts: Array<JobAttempt>;
  workflow: Array<JobRecord>;
  logs: Array<JobLogRecord>;
}
