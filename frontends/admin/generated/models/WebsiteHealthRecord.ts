export interface WebsiteHealthRecord {
  status: "NEVER" | "PASSED" | "FAILED";
  checked_at: string | null;
  url: string | null;
  commit: string | null;
  sequence: number | null;
  stale: boolean;
  failures: Array<string>;
}
