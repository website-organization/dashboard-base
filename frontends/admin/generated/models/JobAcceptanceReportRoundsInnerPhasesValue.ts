export interface JobAcceptanceReportRoundsInnerPhasesValue {
  label: string;
  status: "PENDING" | "RUNNING" | "PASSED" | "FAILED" | "BLOCKED";
  started_at: string | null;
  finished_at: string | null;
  reused: boolean;
}
