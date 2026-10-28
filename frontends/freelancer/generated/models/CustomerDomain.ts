import type { DomainDnsResult } from "./DomainDnsResult";
export interface CustomerDomain {
  hostname: string | null;
  version: number;
  confirmation_token: string;
  payment_confirmed: boolean;
  dns_ready: boolean;
  tls_ready: boolean;
  live: boolean;
  publication_status:
    | "NOT_REQUESTED"
    | "WAITING_PAYMENT"
    | "WAITING_DNS"
    | "WAITING_PREVIEW"
    | "WAITING_CAPACITY"
    | "QUEUED"
    | "WAITING_DEPLOYMENT"
    | "VERIFYING"
    | "LIVE"
    | "FAILED";
  publication_error: string | null;
  tls_checked_at: string | null;
  checked_at: string | null;
  result: DomainDnsResult | null;
  ipv4: Array<string>;
  ipv6: Array<string>;
  verification_name: string | null;
  verification_value: string | null;
}
