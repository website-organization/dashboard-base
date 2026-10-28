import type { BillingDetails } from "./BillingDetails";
export interface CustomerOffer {
  customer_id: string;
  preview_url: string;
  preview_available: boolean;
  setup_amount: string;
  annual_amount: string;
  invoice_amount: string;
  tax_rate: string | null;
  tax_amount: string | null;
  net_amount: string | null;
  received_amount: string;
  outstanding_amount: string;
  overpaid_amount: string;
  payment_checked_at: string | null;
  status: string;
  reference: string | null;
  invoice_download_url: string | null;
  terms_version: string | null;
  terms_text: string;
  confirmation_token: string | null;
  ordering_available: boolean;
  billing: BillingDetails | null;
  domain: string | null;
  dns_ready: boolean;
  tls_ready: boolean;
  live: boolean;
}
