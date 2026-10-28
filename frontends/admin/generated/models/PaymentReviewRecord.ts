export interface PaymentReviewRecord {
  id: number;
  actor: string;
  previous_invoice: string | null;
  invoice: string | null;
  reason: string;
  created_at: string;
}
