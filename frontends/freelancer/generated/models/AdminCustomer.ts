import type { WebsiteApproval } from "./WebsiteApproval";
import type { BillingDetails } from "./BillingDetails";
import type { CustomerDocument } from "./CustomerDocument";
export interface AdminCustomer {
  target_id: number;
  customer_id: string;
  slug: string;
  contact_person: string;
  email: string;
  phone_number: string;
  source_url: string;
  billing: BillingDetails | null;
  category: "EMAIL_APPROVED" | "INVOICE_REQUESTED" | "PAID_WAITING_APPROVAL" | "PAID_IN_PROGRESS" | "PAID_LIVE" | "NO_CONSENT";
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
