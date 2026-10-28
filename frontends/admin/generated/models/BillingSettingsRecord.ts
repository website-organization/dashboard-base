export interface BillingSettingsRecord {
  version: number;
  company_name: string;
  street_name: string;
  house_number: string;
  postal_code: string;
  city: string;
  country_code: string;
  country_name: string;
  email: string;
  tax_id: string;
  iban: string;
  bic: string;
  tax_rate: string;
  tax_exemption: string;
  tax_included: boolean;
  ready: boolean;
  missing_fields: Array<string>;
  updated_at: string;
}
