import type { OriginalEvidenceView } from "./OriginalEvidenceView";
export interface OriginalEvidenceDetail {
  index: number;
  source_sha256: string;
  document_sha256: string;
  source: unknown;
  catalogue?: unknown;
  positions?: Array<unknown>;
  findings: Array<unknown>;
  views: Array<OriginalEvidenceView>;
}
