export interface PanoramaPosition {
  pan: number;
  tilt: number;
  fov: number;
}

export interface PanoramaSceneContract {
  url: string;
  camera: { start: PanoramaPosition; min: PanoramaPosition; max: PanoramaPosition };
  fov_mode: number;
  faces: string[];
  control: Record<string, string>;
  autorotate: Record<string, string>;
  hotspots: { pan: number; tilt: number; scene: string; appearance: { sha256: string; width: number; height: number } | null }[];
}

export interface PanoramaContract {
  id: string;
  case_id: string;
  source_sha256: string;
  contract_sha256: string;
  initial: string;
  scenes: PanoramaSceneContract[];
  navigation: { label: string; scene: string | null; url: string | null }[];
  information: { texts: string[]; images: string[]; links: { text: string; url: string }[] };
  provenance: { texts: string[]; links: { text: string; url: string }[] };
  loading?: { label: string; script_url: string; script_sha256: string } & (
    | { policy: 1 }
    | { policy: 2; original_label: string; language: string; localization_sha256: string }
  );
}

export interface PanoramaLoadingProof {
  label: string;
  scene: string;
  percentages: number[];
  closed: true;
  completion_after_resources: true;
}

export interface PanoramaCameraProof {
  yaw: number;
  pitch: number;
  hfov: number;
}

export interface PanoramaImageProof {
  scene: string;
  phase: string;
  pose: PanoramaCameraProof;
  file: string;
  sha256: string;
  bytes: number;
}

export interface PanoramaProof {
  id: string;
  case_id: string;
  source_sha256: string;
  contract_sha256: string;
  scenes: string[];
  transitions: { scene: string; index: number; target: string; interaction: "pointer" | "keyboard" }[];
  controls: Record<string, string>;
  navigation: string[];
  information: "PASSED" | "NOT_REQUIRED";
  provenance: "PASSED" | "NOT_REQUIRED";
  images: PanoramaImageProof[];
  loading?: PanoramaLoadingProof;
}
