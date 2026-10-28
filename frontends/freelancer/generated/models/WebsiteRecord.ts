import type { WebsiteHealthRecord } from "./WebsiteHealthRecord";
export interface WebsiteRecord {
  slug: string;
  name: string;
  mode: "DEMO" | "PREVIEW" | "LIVE" | "UNPUBLISHED";
  publication_status: "PUBLISHED" | "READY" | "REVIEW_PENDING" | "PUBLICATION_PENDING" | "BUILD_PENDING" | "FAILED" | "NOT_PUBLISHED" | "LIVE";
  preview_status: string | null;
  preview_url: string | null;
  production_url: string | null;
  domain: string | null;
  customer_id: string | null;
  customer_url: string | null;
  commit: string | null;
  published_at: string | null;
  build_status: string | null;
  error: string | null;
  health_mode: "preview" | "production";
  last_health_mode: "preview" | "production" | null;
  health: WebsiteHealthRecord;
}
