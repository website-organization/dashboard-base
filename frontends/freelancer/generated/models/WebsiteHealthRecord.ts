export interface WebsiteHealthRecord {
  status: "NEVER" | "PASSED" | "FAILED";
  checked_at: Date | null;
  url: string | null;
  commit: string | null;
  sequence: number | null;
  stale: boolean;
  failures: Array<string>;
}
