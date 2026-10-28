export interface PaymentAssignmentRequest {
  invoice_reference: string | null;
  version: number;
  confirmed: boolean;
  reason: string;
}
