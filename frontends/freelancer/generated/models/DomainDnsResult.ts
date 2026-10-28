import type { DomainDnsResultChecksInner } from "./DomainDnsResultChecksInner";
export interface DomainDnsResult {
  status: "PASSED" | "FAILED";
  checked_at: string;
  failures: Array<"DNS_UNAVAILABLE" | "IPV4_MISMATCH" | "IPV6_MISMATCH" | "OWNERSHIP_MISSING">;
  checks: Array<DomainDnsResultChecksInner>;
}
