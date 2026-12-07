import type { JobAdminChangeCall } from "./JobAdminChangeCall";
export interface JobAdminChangeGoal {
  id: string;
  title: string;
  prompt: string;
  media_ids?: Array<string>;
  files: Array<string>;
  depends_on: Array<string>;
  acceptance: Array<string>;
  status?: string;
  started_at?: string | null;
  finished_at?: string | null;
  error?: string | null;
  output?: string | null;
  calls?: Array<JobAdminChangeCall>;
}
