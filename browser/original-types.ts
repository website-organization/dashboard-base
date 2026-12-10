import type { OriginalInteractions, OriginalInteractionResume } from "./original-interactions.js";
import type { ModelObservation } from "./original-model.js";
import type { OriginalMapMenus } from "./original-map-menus.js";
import type { BookletTarget } from "./original-booklet-targets.js";
import type { BookletObservation } from "./original-booklet.js";
export interface OriginalAuditTask {
  kind: "original-audit";
  id: string;
  build_id: number;
  page_index: number;
  expires_at: string;
  payload_sha256: string;
}

export interface OriginalAuditPayload {
  source_sha256: string;
  archive_id: string;
  manifest_sha256: string;
  url: string;
  aliases: string[];
  document_sha256: string;
  catalogs?: OriginalCatalogTarget[];
  interaction_resume?: Record<string, OriginalInteractionResume>;
  capture_scope?: "FUNCTION_INTENT";
  map_frame_url?: string;
  booklet_pages?: string[];
  booklet_actions?: BookletTarget[];
  models?: { url: string; sha256: string }[];
}

export interface OriginalResource {
  url: string;
  final_url: string;
  sha256: string;
  size: number;
  content_type: string;
}

export interface OriginalDom {
  forms?: { control: number; controls: number[]; markup: string; private_values_removed: true; base_url?: string }[];
  title: string;
  language: string;
  texts: string[];
  links: { url: string; text: string }[];
  media: { url: string; alt: string; width: number; height: number; natural_width: number; natural_height: number }[];
  controls: { tag: string; attributes: Record<string, string>; text: string }[];
  frames: string[];
}

export interface OriginalAuditView {
  width: number;
  interactions?: OriginalInteractions;
  booklet?: BookletObservation;
  model?: ModelObservation;
  map_menus?: OriginalMapMenus;
  panorama?: OriginalPanoramaObservation;
  slider?: OriginalSliderObservation;
  lightbox?: OriginalLightboxObservation;
  catalog?: OriginalCatalogObservation;
  document: OriginalDom;
  requests: {
    url: string;
    method: string;
    resource_type: string;
    status: "ARCHIVED" | "MISSING" | "AMBIGUOUS" | "BLOCKED";
    sha256: string | null;
    request_body_sha256?: string;
  }[];
  errors: string[];
  screenshot: { file: string; sha256: string; bytes: number };
  full_height?: number;
  full_width?: number;
}

export interface OriginalAuditProof {
  id: string;
  build_id: number;
  page_index: number;
  source_sha256: string;
  manifest_sha256: string;
  document_sha256: string;
  checked_at: string;
  status: "CAPTURED" | "FAILED";
  views: OriginalAuditView[];
  error: string | null;
  diagnostic: string | null;
}
import type { OriginalPanoramaObservation } from "./original-panorama-types.js";
import type { OriginalSliderObservation } from "./original-slider-types.js";
import type { OriginalLightboxObservation } from "./original-lightbox-types.js";
import type { OriginalCatalogObservation, OriginalCatalogTarget } from "./original-catalog-types.js";
