import type { OriginalEvidenceView } from "./OriginalEvidenceView";
import type { RebuildPlanEvidence } from "./RebuildPlanEvidence";
export interface OriginalEvidenceDetail {
  index: number;
  source_sha256: string;
  document_sha256: string;
  source: unknown;
  catalogue?: unknown;
  panorama_quality?: unknown;
  rebuild_plan?: RebuildPlanEvidence | null;
  positions?: Array<unknown>;
  findings: Array<unknown>;
  views: Array<OriginalEvidenceView>;
}
