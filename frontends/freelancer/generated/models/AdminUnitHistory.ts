import type { AdminTestRun } from "./AdminTestRun";
export interface AdminUnitHistory {
  items: Array<AdminTestRun>;
  active: Array<AdminTestRun>;
  total: number;
  page: number;
  page_size: 10 | 20 | 50;
}
