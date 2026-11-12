import type { E2ERunSummary } from "./E2ERunSummary";
export interface E2EHistory {
  items: Array<E2ERunSummary>;
  active: Array<E2ERunSummary>;
  total: number;
  page: number;
  page_size: 10 | 20 | 50;
}
