export interface JobAttempt {
  number: number;
  started_at: string;
  ended_at: string | null;
  result: "RUNNING" | "DONE" | "FAILED" | "CANCELLED" | "DEFERRED" | "INTERRUPTED" | "UNKNOWN";
  error: string | null;
  legacy: boolean;
}
