import type { InteractiveTestRun } from "./InteractiveTestRun";
export interface InteractiveTestPage {
  runs: Array<InteractiveTestRun>;
  prerequisite_error: string | null;
}
