export interface PresentationImage {
  file: string;
  sha256: string;
  bytes: number;
}

export interface PresentationPage {
  path: string;
  capture_error?: string;
  sampled?: boolean;
  height: number;
  viewport_height: number;
  layout_width?: number;
  tiles: { top: number; image: PresentationImage }[];
}
