export interface JobInspectionResult {
  width: number;
  status: "PASSED" | "FAILED";
  duration_ms: number | null;
  completed_steps: number | null;
  failed_step: number | null;
  error: string | null;
}
