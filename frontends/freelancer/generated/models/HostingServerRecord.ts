import type { HostingCapacity } from "./HostingCapacity";
import type { HostingMeasurement } from "./HostingMeasurement";
export interface HostingServerRecord {
  id: string;
  ipv4: string;
  role: "PRODUCTION" | "PREVIEW";
  disk_limit_bytes: number;
  site_limit: number;
  active: boolean;
  version: number;
  state: "READY" | "UNREACHABLE" | "STALE" | "DISABLED";
  measured_at: string | null;
  assigned_customers: number;
  measurement: HostingMeasurement | null;
  capacity: HostingCapacity | null;
}
