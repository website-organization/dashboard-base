import type { RebuildPlanBlocker } from "./RebuildPlanBlocker";
export interface RebuildPlanEvidence {
  scope_status: "PENDING" | "PROPOSED" | "PLANNED" | "READY" | "BLOCKED";
  overall_status: "PLANNING" | "PLANNED" | "BLOCKED" | "APPROVED" | "INVALID";
  overview: string | null;
  layout: string | null;
  improvements: Array<string>;
  blockers: Array<RebuildPlanBlocker>;
  record: unknown;
}
