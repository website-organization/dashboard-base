import type { PortalRequestRecord } from "./PortalRequestRecord";
export interface PortalState {
  preview_message: string;
  ordering_url: string | null;
  customer_label: string;
  slug: string;
  csrf_token: string;
  updates_available: boolean;
  subscription_until: string | null;
  preview_available: boolean;
  preview_url: string | null;
  preview_version: string | null;
  acceptance_token: string | null;
  undo_token: string | null;
  preview_accepted: boolean;
  accepted_at: string | null;
  accepted_version: string | null;
  active_request: boolean;
  requests: Array<PortalRequestRecord>;
}
