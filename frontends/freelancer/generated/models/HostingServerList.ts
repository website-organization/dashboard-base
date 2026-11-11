import type { HostingOverview } from "./HostingOverview";
import type { HostingServerRecord } from "./HostingServerRecord";
export interface HostingServerList {
  items: Array<HostingServerRecord>;
  preview: HostingServerRecord | null;
  overview: HostingOverview;
}
