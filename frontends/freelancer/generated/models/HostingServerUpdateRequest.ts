export interface HostingServerUpdateRequest {
  ipv4: string;
  active: boolean;
  bandwidth_ceiling_bps: number | null;
  bandwidth_source: string | null;
  version: number;
}
