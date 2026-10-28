export interface OfferSettingsRequest {
  version: number;
  setup_amount: string;
  annual_amount: string;
  service_scope: string;
  duration: string;
  payment_terms: string;
  cancellation: string;
}
