export interface HostingPoint {
  observed_at: string;
  free_bytes: number;
  ram_available_bytes: number;
  cpu_ratio: number | null;
  rx_bytes_per_second: number | null;
  tx_bytes_per_second: number | null;
}
