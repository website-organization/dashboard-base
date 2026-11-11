export interface AdminTestCase {
  name: string;
  status: "PASSED" | "FAILED" | "SKIPPED";
  duration_ms: number;
  message: string | null;
  kind: "EXAMPLE" | "PARAMETERIZED" | "PROPERTY_EXAMPLE";
}
