import type { HostingResources } from "./HostingResources";
export interface HostingAssessment {
  state: "AVAILABLE" | "PREPARE" | "EXHAUSTED" | "UNKNOWN" | "FAULT" | "BUSY";
  reasons: Array<string>;
  samples: number;
  window_minutes: number;
  covered_seconds: number;
  resources: HostingResources | null;
}
