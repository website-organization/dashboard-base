export interface PresentationImage {
  file: string;
  sha256: string;
  bytes: number;
}

export interface PresentationPage {
  path: string;
  capture_error?: string;
  height: number;
  viewport_height: number;
  tiles: { top: number; image: PresentationImage }[];
}
