export interface LeadDecisionChange {
  target_id: number;
  status: "EMAIL_APPROVED" | "REJECTED" | "NOT_SUITABLE";
  consent?: boolean;
  media_consent?: string;
}
