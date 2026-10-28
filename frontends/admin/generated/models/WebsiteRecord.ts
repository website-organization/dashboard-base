import type { WebsiteHealthRecord } from "./WebsiteHealthRecord";
export interface WebsiteRecord {
  slug: string;
  name: string;
  mode: "DEMO" | "PREVIEW" | "LIVE" | "UNPUBLISHED";
  publication_status:
    | "PUBLISHED"
    | "READY"
    | "REVIEW_PENDING"
    | "PUBLICATION_PENDING"
    | "BUILD_PENDING"
    | "FAILED"
    | "NOT_PUBLISHED"
    | "LIVE"
    | "EXPIRED"
    | "RETIRED";
  preview_status: string | null;
  preview_url: string | null;
  production_url: string | null;
  domain: string | null;
  customer_id: string | null;
  hosting_server_id: string | null;
  hosting_ipv4: string | null;
  preview_hosting_ipv4: string;
  demo_first_published_at: string | null;
  demo_expires_at: string | null;
  demo_retired_at: string | null;
  demo_lifecycle_status: "UNASSIGNED" | "NOT_PUBLISHED" | "ACTIVE" | "EXPIRED" | "PAID_PENDING_LIVE" | "RETIRED";
  customer_url: string | null;
  commit: string | null;
  published_at: string | null;
  live_published_at: string | null;
  build_status: string | null;
  error: string | null;
  health_mode: "preview" | "production";
  last_health_mode: "preview" | "production" | null;
  health: WebsiteHealthRecord;
}
