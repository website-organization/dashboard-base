import type { JobLogRecord } from "./JobLogRecord";
export interface E2EFullReportAllOfExecutionLogs {
  items: Array<JobLogRecord>;
  count: number;
  through_id: number;
  complete: boolean;
}
