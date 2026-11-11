export interface JobRecord {
  id: number;
  kind: string;
  label: string;
  status: string;
  status_label: string;
  attempts: number;
  last_error: string | null;
  reason: string | null;
  step: string;
  system: boolean;
  customer_id: string | null;
  target_id: number | null;
  customer_name: string | null;
  slug: string | null;
  domain: string | null;
  can_retry: boolean;
  retry_blocked_reason: string | null;
  at: string | null;
  available_at: string;
  created_at: string | null;
  started_at: string | null;
  finished_at: string | null;
  website_available: boolean;
  review_url: string | null;
}
