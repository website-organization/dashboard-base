import type { CollectionLayerContract } from "./collection-layers.js";

export interface CollectionEntryContract {
  id: string;
  name: string;
  latitude: number;
  longitude: number;
  color: string;
  source_sha256: string;
  text: string;
  links: string[];
  tooltips: string[];
  images: { sha256: string; width: number; height: number; alt: string }[];
}

export interface CollectionBackgroundContract {
  id: string;
  name: string;
  template: string;
}

export interface FunctionCollectionContract {
  layers?: CollectionLayerContract[];
  print_policy?: 1;
  backup_sha256?: string;
  export_points?: { name_sha256: string; description_sha256: string; elevation: number | null }[];
  id: string;
  case_id: string;
  selector: string;
  source_sha256: string;
  contract_sha256: string;
  language: string;
  title: string;
  entries: CollectionEntryContract[];
  backgrounds: CollectionBackgroundContract[];
}

export interface FunctionCollectionProof {
  id: string;
  case_id: string;
  contract_sha256: string;
  entries: {
    id: string;
    source_sha256: string;
    images: number;
    checks: Record<"text" | "images" | "links" | "layout" | "keyboard" | "marker", "PASSED">;
  }[];
  controls: Record<"activation" | "zoom" | "bounds" | "filter" | "fullscreen" | "search" | "location" | "measurement", "PASSED"> & {
    print?: "PASSED";
    data_exports?: "PASSED";
    map_backup?: "PASSED";
    layers?: "PASSED";
  };
  backgrounds: { id: string; tile_sha256: string }[];
}

export interface FunctionCollectionFailure {
  id: string;
  case_id: string;
  contract_sha256: string;
  stage: "locations" | "controls" | "backgrounds";
  subject_id: string;
  error: string;
}
