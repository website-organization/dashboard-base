import type { OriginalDom } from "./original-types.js";
import type { OriginalInteractionAction } from "./original-interaction-targets.js";

export interface OriginalInteractionState {
  actions: OriginalInteractionAction[];
  before_sha256: string;
  after_sha256: string | null;
  status: "CAPTURED" | "UNAVAILABLE";
  document: OriginalDom | null;
  url: string;
  error: string | null;
  request_start: number;
  request_end: number;
}

export interface OriginalInteractionResume {
  previous_sha256: string;
  continuation: OriginalInteractionAction[][];
  observed: string[];
  queued: string[];
  omitted: number;
}

export interface OriginalInteractions {
  previous_sha256: string | null;
  continuation: OriginalInteractionAction[][];
  observed: string[];
  queued: string[];
  omitted: number;
  policy: 1 | 2;
  scope?: "FUNCTION_INTENT";
  execution_verified?: false;
  functions?: { control: number; status: "DECLARED" | "UNRESOLVED"; intended_behavior: string | null; evidence: OriginalDom["controls"][number] }[];
  complete: boolean;
  states: OriginalInteractionState[];
  pending: number;
  limitations: string[];
}
