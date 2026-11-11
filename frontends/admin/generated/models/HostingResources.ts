export interface HostingResources {
  cpu_average: number;
  cpu_p95: number;
  cpu_peak: number;
  cpu_current: number;
  cpu_reserved_ratio: number;
  ram_available_min_bytes: number;
  ram_available_p05_bytes: number;
  ram_current_available_bytes: number;
  ram_total_bytes: number;
  ram_reserved_bytes: number;
  ram_operating_bytes: number;
  network_p95_bps: number;
  network_peak_bps: number;
  network_reserved_bps: number;
  bandwidth_ceiling_bps: number | null;
  bandwidth_source: string | null;
  response_p95_peak_seconds: number | null;
  origin_healthy: boolean;
  network_faults: number;
  http_error_ratio_peak: number;
  request_windows_complete: boolean;
  origin_latency_peak_seconds: number;
}
