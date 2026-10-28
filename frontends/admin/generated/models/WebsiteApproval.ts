export interface WebsiteApproval {
  slug: string;
  customer_id: string | null;
  build_id: number | null;
  commit: string | null;
  sequence: number | null;
  status: "UNAVAILABLE" | "REVIEW_REQUIRED" | "APPROVED";
  can_approve: boolean;
  reason: string | null;
  required_checks: Array<
    | "desktop_navigation"
    | "desktop_layout"
    | "desktop_media"
    | "desktop_functions"
    | "mobile_navigation"
    | "mobile_layout"
    | "mobile_media"
    | "mobile_functions"
  >;
  approved_at: string | null;
  approved_by: number | null;
}
