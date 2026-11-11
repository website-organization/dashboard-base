import type { JobRecord } from "./JobRecord";
import type { JobPageCounts } from "./JobPageCounts";
export interface JobPage {
  items: Array<JobRecord>;
  total: number;
  counts: JobPageCounts;
  observed_at: string;
}
