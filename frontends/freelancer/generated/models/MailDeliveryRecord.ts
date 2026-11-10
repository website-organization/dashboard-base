export interface MailDeliveryRecord {
  id: number;
  customer_id: string;
  template: "PREVIEW" | "INVOICE" | "OTHER";
  recipient: string;
  status: "PREPARED" | "SENDING" | "UNCERTAIN" | "SENT";
  message_id: string;
  created_at: string;
  sent_at: string | null;
  last_error: string | null;
  job_id: number | null;
  job_status: string | null;
}
