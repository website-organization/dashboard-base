import type { JobAttempt } from "./JobAttempt";
import type { JobLogRecord } from "./JobLogRecord";
export interface JobActivity {
  attempts: Array<JobAttempt>;
  logs: Array<JobLogRecord>;
}
