import type { PortalRequestRecord } from "./PortalRequestRecord";
export interface PortalState {
  customer_label: string;
  slug: string;
  csrf_token: string;
  updates_available: boolean;
  subscription_until: string | null;
  preview_available: boolean;
  preview_url: string | null;
  active_request: boolean;
  requests: Array<PortalRequestRecord>;
}
