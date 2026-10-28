import type { DomainDnsResultChecksInnerRecords } from "./DomainDnsResultChecksInnerRecords";
export interface DomainDnsResultChecksInner {
  resolver: string;
  available: boolean;
  records: DomainDnsResultChecksInnerRecords;
}
