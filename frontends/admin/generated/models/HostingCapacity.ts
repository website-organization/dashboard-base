import type { HostingAssessment } from "./HostingAssessment";
export interface HostingCapacity {
  reserved_bytes: number;
  reserved_publications: number;
  operating_headroom_bytes: number;
  total_bytes: number;
  available_bytes: number;
  disk_ratio: number;
  disk_growth_bytes_per_day: number | null;
  reference_release_bytes: number;
  assessment: HostingAssessment;
}
