export interface JobWebsiteMappedElement {
  id: string;
  kind: string;
  original: string;
  necessity: "REQUIRED" | "USEFUL" | "UNNECESSARY";
  treatment: "PRESERVE" | "IMPROVE" | "REPLACE" | "DISCARD";
  reason: string;
  replacement: string | null;
  placements: Array<string>;
}
