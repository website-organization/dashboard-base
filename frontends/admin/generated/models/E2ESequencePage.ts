import type { E2ESequence } from "./E2ESequence";
export interface E2ESequencePage {
  items: Array<E2ESequence>;
  active: Array<E2ESequence>;
  total: number;
  page: number;
  page_size: 10 | 20 | 50;
}
