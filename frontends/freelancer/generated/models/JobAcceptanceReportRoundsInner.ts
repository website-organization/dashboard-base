import type { JobAcceptancePlan } from "./JobAcceptancePlan";
import type { JobAcceptanceReportRoundsInnerPhasesValue } from "./JobAcceptanceReportRoundsInnerPhasesValue";
import type { JobAcceptanceCheck } from "./JobAcceptanceCheck";
export interface JobAcceptanceReportRoundsInner {
  plan?: JobAcceptancePlan | null;
  number: number;
  started_at: string;
  finished_at?: string;
  checks?: Array<JobAcceptanceCheck>;
  phases: { [key: string]: JobAcceptanceReportRoundsInnerPhasesValue };
}
