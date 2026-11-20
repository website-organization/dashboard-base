export interface PresentationEvidenceItem {
  capture_sha256: string;
  screenshot_sha256: string;
  path: string;
  width: 1440 | 390;
  top: number;
  commit: string;
  sequence: number;
  created_at: string;
  current_version: boolean;
}
