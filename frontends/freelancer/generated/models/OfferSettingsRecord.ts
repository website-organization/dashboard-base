export interface OfferSettingsRecord {
  version: number;
  setup_amount: string;
  annual_amount: string;
  service_scope: string;
  duration: string;
  payment_terms: string;
  cancellation: string;
  invoice_amount: string | null;
  terms_version: string | null;
  terms_text: string;
  updated_at: string;
  tax_rate: string | null;
  tax_included: boolean | null;
}
