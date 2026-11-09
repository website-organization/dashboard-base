export interface MockBrowserCheck {
  operation: string;
  status: "PENDING" | "PASSED" | "FAILED";
  checked_at: string | null;
  checks: Array<string>;
  error: string | null;
}
