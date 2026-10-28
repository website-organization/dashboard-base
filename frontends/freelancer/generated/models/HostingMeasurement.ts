export interface HostingMeasurement {
  total_bytes: number;
  used_bytes: number;
  free_bytes: number;
  website_count: number;
  rx_bytes: number;
  tx_bytes: number;
  rx_bytes_per_second: number | null;
  tx_bytes_per_second: number | null;
  interfaces: Array<string>;
}
