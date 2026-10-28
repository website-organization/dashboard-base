export interface HostingCapacity {
  reserved_bytes: number;
  reserved_slots: number;
  operating_headroom_bytes: number;
  disk_limit_bytes: number;
  available_bytes: number;
  available_slots: number;
  disk_ratio: number;
  site_ratio: number;
}
