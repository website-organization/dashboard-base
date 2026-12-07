export interface WebsiteApproval {
  slug: string;
  customer_id: string | null;
  build_id: number | null;
  commit: string | null;
  sequence: number | null;
  status: "UNAVAILABLE" | "REVIEW_REQUIRED" | "APPROVED";
  can_approve: boolean;
  reason: string | null;
  approved_at: string | null;
  approved_by: number | null;
}
