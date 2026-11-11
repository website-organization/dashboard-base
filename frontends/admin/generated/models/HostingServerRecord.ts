import type { HostingPoint } from "./HostingPoint";
import type { HostingCapacity } from "./HostingCapacity";
import type { HostingMeasurement } from "./HostingMeasurement";
export interface HostingServerRecord {
  id: string;
  ipv4: string;
  role: "PRODUCTION" | "PREVIEW";
  active: boolean;
  version: number;
  state: "READY" | "UNREACHABLE" | "STALE" | "DISABLED";
  measured_at: string | null;
  bandwidth_ceiling_bps: number | null;
  bandwidth_source: string | null;
  assigned_customers: number;
  live_websites: number;
  history: Array<HostingPoint>;
  measurement: HostingMeasurement | null;
  capacity: HostingCapacity | null;
}
