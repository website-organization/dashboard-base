import type { MobileInput } from "./MobileInput";
export interface MobileViewerRequest {
  scope: string;
  kind: "original" | "published" | "working";
  tab: string;
  generation?: string;
  action: "open" | "heartbeat" | "input" | "release";
  events?: Array<MobileInput>;
}
