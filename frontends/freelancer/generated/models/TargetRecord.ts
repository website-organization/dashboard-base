export interface TargetRecord {
  media_consent: string | null;
  id: number;
  url: string;
  contact_person: string;
  email: string;
  phone_number: string;
  telephone_status: string;
  email_approved: boolean;
  freelancer_id: number | null;
  customer_id: string | null;
  preview_status: string | null;
  invoice_status: string | null;
  paid: boolean;
  live: boolean;
  consent_at: string | null;
}
