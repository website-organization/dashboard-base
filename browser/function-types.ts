export const functionInteractions = [
  "click",
  "contextclick",
  "resize",
  "fill",
  "select",
  "check",
  "uncheck",
  "press",
  "hover",
  "drag",
  "wheel",
  "tour",
  "download",
  "form",
] as const;

export interface FunctionStep {
  kind:
    | "click"
    | "contextclick"
    | "resize"
    | "fill"
    | "select"
    | "check"
    | "uncheck"
    | "press"
    | "hover"
    | "drag"
    | "wheel"
    | "tour"
    | "download"
    | "form"
    | "text"
    | "value"
    | "count"
    | "visible"
    | "hidden"
    | "attribute"
    | "range"
    | "size"
    | "frame"
    | "url";
  selector: string;
  value: string;
  attribute: string;
}

export interface FunctionCase {
  id: string;
  path: string;
  description: string;
  steps: FunctionStep[];
}

export interface FunctionResult {
  id: string;
  status: "PASSED" | "FAILED";
  completed_steps: number;
  failed_step: number | null;
  error: string | null;
  duration_ms: number;
}
