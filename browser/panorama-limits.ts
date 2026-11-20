import type { PanoramaCameraProof, PanoramaSceneContract } from "./panorama-types.js";

export function originalPanoramaFovBounds(scene: PanoramaSceneContract, width: number, height: number): { min: number; max: number } {
  const mode = scene.fov_mode;
  const factor = mode === 1 ? 1 : mode === 2 ? width / Math.hypot(width, height) : mode === 3 ? Math.min(width / height, 4 / 3) : width / height;
  const horizontal = scene.camera.max.pan - scene.camera.min.pan;
  const vertical = scene.camera.max.tilt - scene.camera.min.tilt;
  const projected = Math.min(
    2 * Math.atan(factor * Math.tan((scene.camera.max.fov * Math.PI) / 360)),
    horizontal < 180 ? (horizontal * Math.PI) / 180 : Infinity,
    vertical < 180 ? 2 * Math.atan((width / height) * Math.tan((vertical * Math.PI) / 360)) : Infinity,
  );
  const max = (360 / Math.PI) * Math.atan(Math.tan(projected / 2) / factor);
  return { min: Math.min(scene.camera.min.fov, max), max };
}

export function assertOriginalPanoramaBounds(
  scene: PanoramaSceneContract,
  pose: PanoramaCameraProof,
  fov: number,
  width: number,
  height: number,
): void {
  const limits = originalPanoramaFovBounds(scene, width, height);
  if (fov < limits.min - 0.3 || fov > limits.max + 0.3) throw new Error("FUNCTION_PANORAMA_ZOOM_BOUNDS");
  const vertical = (360 / Math.PI) * Math.atan((Math.tan((pose.hfov * Math.PI) / 360) * height) / width);
  const minimum = scene.camera.min.tilt === -90 ? -90 : scene.camera.min.tilt + vertical / 2;
  const maximum = scene.camera.max.tilt === 90 ? 90 : scene.camera.max.tilt - vertical / 2;
  if (pose.pitch < minimum - 0.3 || pose.pitch > maximum + 0.3) throw new Error("FUNCTION_PANORAMA_PITCH_BOUNDS");
  const horizontal = scene.camera.max.pan - scene.camera.min.pan;
  const offset = pose.yaw + (scene.camera.max.pan + scene.camera.min.pan) / 2;
  const delta = ((((offset + 180) % 360) + 360) % 360) - 180;
  const tangent = Math.tan((vertical * Math.PI) / 360);
  const remainder = pose.pitch === 0 ? Infinity : 1 / Math.tan((Math.abs(pose.pitch) * Math.PI) / 180) - tangent;
  const extra = remainder > 0 ? ((180 / Math.PI) * Math.atan(tangent / remainder) * horizontal) / 360 : 0;
  if (horizontal < 360 && Math.abs(delta) > Math.max(0, (horizontal - pose.hfov) / 2 - extra) + 0.3) throw new Error("FUNCTION_PANORAMA_YAW_BOUNDS");
}
