import type { OriginalDom } from "./original-types.js";

export interface OriginalCatalogTarget {
  id: string;
  category: number;
  language: string;
  trigger: string;
  url: string;
  response_sha256: string;
}

export interface OriginalCatalogState extends OriginalCatalogTarget {
  at: number;
  captured_at: number;
  request_body_sha256: string;
  texts: string[];
  links: OriginalDom["links"];
  media: OriginalDom["media"];
}

export interface OriginalCatalogObservation {
  policy: 1;
  script_sha256: string;
  script_response_sha256: string;
  states: OriginalCatalogState[];
}
