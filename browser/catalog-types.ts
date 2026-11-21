export interface CatalogProductContract {
  title: string;
  description: string;
  action: string;
  path: string;
  image: { sha256: string; width: number; height: number; alt: string; viewport_limits?: Record<string, [number, number]> };
}

export interface CatalogEntryContract {
  id: string;
  label: string;
  anchors: { trigger: string | null; panel: string | null };
  letter: string;
  group: string;
  response_sha256: string;
  texts: string[];
  products: CatalogProductContract[];
}

export interface FunctionCatalogContract {
  id: string;
  case_id: string;
  selector: string;
  source_sha256: string;
  contract_sha256: string;
  entries: CatalogEntryContract[];
  contact: { href: string; label: string };
}

export interface CatalogStateProof {
  id: string;
  response_sha256: string;
  products: number;
  checks: Record<"text" | "images" | "links" | "layout" | "keyboard", "PASSED">;
}

export interface FunctionCatalogProof {
  id: string;
  case_id: string;
  contract_sha256: string;
  states: CatalogStateProof[];
  navigation: string[];
  controls: Record<"fragments" | "selection" | "print", "PASSED">;
}
