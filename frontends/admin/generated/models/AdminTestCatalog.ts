import type { AdminTestRun } from "./AdminTestRun";
import type { AdminTestDefinition } from "./AdminTestDefinition";
export interface AdminTestCatalog {
  e2e_ready: boolean;
  unit_tests: Array<AdminTestDefinition>;
  runs: Array<AdminTestRun>;
}
