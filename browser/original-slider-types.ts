import type { OriginalDom } from "./original-types.js";

export interface OriginalSliderState {
  slider: number;
  slide: number;
  total: number;
  action: "CLICK_INDICATOR" | "SINGLE_SLIDE";
  at: number;
  media: OriginalDom["media"];
}

export interface OriginalSliderObservation {
  policy: 1;
  provider: "CMS4D_SLIDER3";
  script_sha256: string;
  states: OriginalSliderState[];
}
