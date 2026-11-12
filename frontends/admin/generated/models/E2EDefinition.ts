import type { E2ERunSummary } from "./E2ERunSummary";
export interface E2EDefinition {
  id: string;
  name: string;
  group: string;
  group_name: string;
  description: string;
  steps: Array<string>;
  ready: boolean;
  unavailable_reason: string | null;
  last_run: E2ERunSummary | null;
}
