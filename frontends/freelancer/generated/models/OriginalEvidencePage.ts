import type { OriginalEvidenceItem } from "./OriginalEvidenceItem";
export interface OriginalEvidencePage {
  items: Array<OriginalEvidenceItem>;
  total: number;
  captured_pages: number;
  capture_complete: boolean;
  inventory_approved: boolean;
  limitations: Array<string>;
}
