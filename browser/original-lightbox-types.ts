import type { OriginalDom } from "./original-types.js";

export interface OriginalLightboxState {
  control: number;
  url: string;
  group: string;
  action: "OPEN_LINK" | "EXPAND_IMAGE";
  at: number;
  closed_at: number;
  media: OriginalDom["media"][number];
}

export interface OriginalLightboxObservation {
  policy: 1;
  provider: "PRETTYPHOTO";
  script_sha256: string;
  states: OriginalLightboxState[];
  unavailable?: {
    control: number;
    url: string;
    group: string;
    reason: "EMPTY_CONTROL";
    at: number;
    width: number;
    height: number;
  }[];
}
