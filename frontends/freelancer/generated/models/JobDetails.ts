import type { JobAttempt } from "./JobAttempt";
import type { JobRecord } from "./JobRecord";
import type { JobLogRecord } from "./JobLogRecord";
export interface JobDetails {
  job: JobRecord;
  attempts: Array<JobAttempt>;
  workflow: Array<JobRecord>;
  logs: Array<JobLogRecord>;
}
