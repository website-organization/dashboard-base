import { setTimeout } from "node:timers/promises";
import type { Locator, Page } from "playwright";
import { performFunctionGesture } from "./function-gestures.js";
import type { PanoramaArtifacts } from "./panorama-artifacts.js";
import { assertPanoramaFrame } from "./panorama-frame.js";
import { assertOriginalPanoramaBounds } from "./panorama-limits.js";
import type { PanoramaCameraProof, PanoramaImageProof, PanoramaSceneContract } from "./panorama-types.js";

export const normalizedYaw = (value: number): number => ((((value + 180) % 360) + 360) % 360) - 180;

export function horizontalPanoramaFov(fov: number, mode: number, width: number, height: number): number {
  const scale = mode === 1 ? 1 : mode === 2 ? width / Math.hypot(width, height) : mode === 3 ? Math.min(width / height, 4 / 3) : width / height;
  return (360 / Math.PI) * Math.atan(scale * Math.tan((fov * Math.PI) / 360));
}

export async function panoramaPosition(
  root: Locator,
  scene: PanoramaSceneContract,
  initial = false,
): Promise<{ pose: PanoramaCameraProof; fov: number }> {
  const bounds = await root.locator("canvas").boundingBox();
  const value = await root.evaluate(
    (node, prefix) => ({
      yaw: node.getAttribute(`${prefix}yaw`),
      pitch: node.getAttribute(`${prefix}pitch`),
      fov: node.getAttribute(`${prefix}fov`),
    }),
    initial ? "data-panorama-start-" : "data-panorama-",
  );
  if (initial && (await root.getAttribute("data-panorama-start-scene")) !== scene.url) throw new Error("FUNCTION_PANORAMA_START_SCENE_CHANGED");
  if (!bounds || bounds.width < 64 || bounds.height < 64 || Object.values(value).some((entry) => !entry || !/^-?[0-9]+(?:\.[0-9]+)?$/.test(entry)))
    throw new Error("FUNCTION_PANORAMA_POSITION");
  const fov = Number(value.fov);
  const pose = { yaw: Number(value.yaw), pitch: Number(value.pitch), hfov: horizontalPanoramaFov(fov, scene.fov_mode, bounds.width, bounds.height) };
  if (Object.values(pose).some((entry) => !Number.isFinite(entry))) throw new Error("FUNCTION_PANORAMA_ZOOM_BOUNDS");
  assertOriginalPanoramaBounds(scene, pose, fov, bounds.width, bounds.height);
  return { pose, fov };
}

export async function waitPanorama(root: Locator, scene: string): Promise<void> {
  const deadline = Date.now() + 20_000;
  while ((await root.getAttribute("data-panorama-scene")) !== scene || (await root.getAttribute("data-panorama-ready")) !== "true") {
    if (Date.now() > deadline) throw new Error("FUNCTION_PANORAMA_SCENE_UNAVAILABLE");
    await setTimeout(50);
  }
}

export async function aimPanorama(page: Page, root: Locator, scene: PanoramaSceneContract, yaw: number, pitch: number): Promise<void> {
  const bounds = await root.locator("canvas").boundingBox();
  if (!bounds) throw new Error("FUNCTION_PANORAMA_AIM_TARGET");
  let horizontalGain = 0;
  let verticalGain = 0;
  for (let index = 0; index < 6; index++) {
    const current = (await panoramaPosition(root, scene)).pose;
    const horizontal = normalizedYaw(yaw - current.yaw);
    const vertical = pitch - current.pitch;
    if (Math.abs(horizontal) < 2 && Math.abs(vertical) < 2) return;
    const dx = Math.max(-80, Math.min(80, horizontal / (horizontalGain || -current.hfov / 100)));
    const dy = Math.max(-80, Math.min(80, vertical / (verticalGain || ((current.hfov / 100) * bounds.height) / bounds.width)));
    if (Math.hypot(dx, dy) < 5) return;
    const coordinates = [50 - dx / 2, 50 - dy / 2, 50 + dx / 2, 50 + dy / 2].map((value) => value.toFixed(4)).join();
    await performFunctionGesture(page, root.locator(".panorama-view"), "drag", coordinates);
    await setTimeout(80);
    const next = (await panoramaPosition(root, scene)).pose;
    if (Math.abs(normalizedYaw(next.yaw - current.yaw)) < 0.1 && Math.abs(next.pitch - current.pitch) < 0.1) return;
    if (Math.abs(dx) > 1 && Math.abs(normalizedYaw(next.yaw - current.yaw)) > 0.1) horizontalGain = normalizedYaw(next.yaw - current.yaw) / dx;
    if (Math.abs(dy) > 1 && Math.abs(next.pitch - current.pitch) > 0.1) verticalGain = (next.pitch - current.pitch) / dy;
  }
}

export async function snapshotPanorama(
  root: Locator,
  scene: PanoramaSceneContract,
  phase: string,
  width: number,
  artifacts: PanoramaArtifacts,
  images: Map<string, string>,
): Promise<PanoramaImageProof> {
  await waitPanorama(root, scene.url);
  await assertPanoramaFrame(root);
  const loaded = new Set(images.values());
  if (scene.faces.some((digest) => !loaded.has(digest))) throw new Error("FUNCTION_PANORAMA_ORIGINAL_FACES_MISSING");
  for (let attempt = 0; attempt < 8; attempt++) {
    const { pose } = await panoramaPosition(root, scene);
    const cssRenderer = root.locator('.pnlm-render-container[data-panorama-renderer="css3"]');
    const frame = (await cssRenderer.count()) === 1 ? cssRenderer : root.locator("canvas");
    const content = await frame.screenshot({
      type: "jpeg",
      quality: 65,
      style: ".pnlm-hotspot-base,.pnlm-panorama-info,.pnlm-load-box{visibility:hidden!important}",
    });
    const next = (await panoramaPosition(root, scene)).pose;
    if (Math.abs(normalizedYaw(pose.yaw - next.yaw)) < 0.05 && Math.abs(pose.pitch - next.pitch) < 0.05 && Math.abs(pose.hfov - next.hfov) < 0.05)
      return { scene: scene.url, phase, pose: next, ...(await artifacts.write(width, content)) };
    await setTimeout(100);
  }
  throw new Error("FUNCTION_PANORAMA_IMAGE_MOVING");
}
