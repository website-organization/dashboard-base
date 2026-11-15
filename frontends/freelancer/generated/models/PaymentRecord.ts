export interface PaymentRecord {
  customer_id: string | null;
  invoice_delivery_id: number | null;
  id: number;
  simulated: boolean;
  version: number;
  amount: string;
  currency: string;
  reference: string;
  booking_date: string;
  status: "UNMATCHED" | "MATCHED" | "REFUND" | "IGNORED";
  review_reason: string | null;
  assignment_source: "NONE" | "AUTOMATIC" | "MANUAL";
  needs_review: boolean;
  invoice_id: number | null;
  invoice_reference: string | null;
  invoice_status: string | null;
  invoice_received_amount: string | null;
  overpaid_amount: string;
  reverses_id: number | null;
  created_at: string;
}
