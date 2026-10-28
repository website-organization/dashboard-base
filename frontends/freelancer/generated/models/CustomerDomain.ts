import type { DomainDnsResult } from "./DomainDnsResult";
export interface CustomerDomain {
  hostname: string | null;
  version: number;
  confirmation_token: string;
  payment_confirmed: boolean;
  dns_ready: boolean;
  tls_ready: boolean;
  live: boolean;
  checked_at: string | null;
  result: DomainDnsResult | null;
  ipv4: Array<string>;
  ipv6: Array<string>;
  verification_name: string | null;
  verification_value: string | null;
}
