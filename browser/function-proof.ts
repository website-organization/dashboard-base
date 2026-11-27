import type { FunctionResult } from "./function-types.js";
import type { FunctionDownloadProof } from "./download-types.js";
import type { FunctionFormProof } from "./form-types.js";
import type { PanoramaProof } from "./panorama-types.js";
import type { FunctionCatalogProof } from "./catalog-types.js";
import type { FunctionCollectionFailure, FunctionCollectionProof } from "./collection-types.js";
import type { PresentationPage } from "./presentation-types.js";
import type { PresentationGeometryFailure } from "./presentation-failure.js";

export interface SourceFunctionView {
  width: number;
  cases: FunctionResult[];
  checks: Record<"navigation" | "layout" | "resources" | "information", "PASSED" | "FAILED">;
  panoramas?: PanoramaProof[];
  downloads?: FunctionDownloadProof[];
  forms?: FunctionFormProof[];
  catalogs?: FunctionCatalogProof[];
  collections?: FunctionCollectionProof[];
  collection_failures?: FunctionCollectionFailure[];
  presentation?: PresentationPage[];
  information_error?: string;
  information_failures?: string[];
  information_geometry?: PresentationGeometryFailure;
}

export interface SourceFunctionProof {
  id: string;
  build_id: number;
  page_index: number;
  source_sha256: string;
  plan_sha256: string;
  checked_at: string;
  views: SourceFunctionView[];
  status: "PASSED" | "FAILED";
  error: string | null;
}
