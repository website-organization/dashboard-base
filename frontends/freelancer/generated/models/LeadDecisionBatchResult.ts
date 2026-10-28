import type { LeadWorkflow } from "./LeadWorkflow";
export interface LeadDecisionBatchResult {
  changed: number;
  workflow: LeadWorkflow;
}
