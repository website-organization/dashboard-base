import type { LeadDecisionChange } from "./LeadDecisionChange";
export interface LeadDecisionBatchRequest {
  revision: number;
  changes: Array<LeadDecisionChange>;
}
