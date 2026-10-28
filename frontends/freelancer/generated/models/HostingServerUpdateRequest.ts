export interface HostingServerUpdateRequest {
  ipv4: string;
  disk_limit_bytes: number;
  site_limit: number;
  active: boolean;
  version: number;
}
