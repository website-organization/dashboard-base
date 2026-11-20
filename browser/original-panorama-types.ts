export interface OriginalPanoramaCamera {
  pan: number;
  tilt: number;
  fov: number;
}

export interface OriginalPanoramaPlayer {
  isLoaded: boolean;
  getPan(): number;
  getTilt(): number;
  getFov(): number;
  setPan(value: number): void;
  setTilt(value: number): void;
  setFov(value: number): void;
  stopAutorotate(): void;
}

export interface OriginalPanoramaEvent {
  phase: string;
  at: number;
  camera: OriginalPanoramaCamera;
}

export interface OriginalPanoramaObservation {
  policy: 1;
  provider: "PANO2VR";
  events: OriginalPanoramaEvent[];
  limits: { requested_fov: number; requested_tilt: number; camera: OriginalPanoramaCamera }[];
  about: { text: string; links: { text: string; url: string }[] } | null;
}
