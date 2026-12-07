export interface MobileInput {
  type: "down" | "move" | "up" | "wheel" | "key" | "text" | "back";
  x?: number;
  y?: number;
  delta?: number;
  key?: string;
}
