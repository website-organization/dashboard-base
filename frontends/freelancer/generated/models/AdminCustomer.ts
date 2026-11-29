import type { WebsiteApproval } from "./WebsiteApproval";
import type { WebsiteHealthRecord } from "./WebsiteHealthRecord";
import type { BillingDetails } from "./BillingDetails";
import type { CustomerDocument } from "./CustomerDocument";
export interface AdminCustomer {
  work: Array<number>;
  preview_health: WebsiteHealthRecord;
  preview_delivery_id: number | null;
  target_id: number;
  customer_id: string;
  slug: string;
  contact_person: string;
  email: string;
  phone_number: string;
  source_url: string;
  billing: BillingDetails | null;
  category:
    | "DEMO_NOT_STARTED"
    | "DEMO_PREPARING"
    | "DEMO_UPDATING"
    | "DEMO_REVIEW"
    | "MAIL_SENT"
    | "INVOICE_REQUESTED"
    | "PAID_DNS_PENDING"
    | "LIVE_PREPARING"
    | "LIVE";
  invoice_status: string | null;
  domain: string | null;
  domain_status: string | null;
  live_published_at: string | null;
  hosting_server_id: string | null;
  customer_url: string;
  preview_url: string;
  approval: WebsiteApproval | null;
  documents: Array<CustomerDocument>;
}
