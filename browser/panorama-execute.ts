import type { Locator, Page } from "playwright";
import type { PanoramaArtifacts } from "./panorama-artifacts.js";
import { aimPanorama, normalizedYaw, panoramaPosition, snapshotPanorama, waitPanorama } from "./panorama-camera.js";
import { panoramaFullscreen, panoramaInformation, panoramaNavigation } from "./panorama-information.js";
import { choosePanorama, panoramaHotspot, panoramaKeyboard, panoramaPointer, panoramaWheel, panoramaZoom } from "./panorama-scenes.js";
import type { PanoramaContract, PanoramaProof } from "./panorama-types.js";

export async function executePanorama(
  page: Page,
  root: Locator,
  tour: PanoramaContract,
  width: number,
  artifacts: PanoramaArtifacts,
  images: Map<string, string>,
): Promise<PanoramaProof> {
  await waitPanorama(root, tour.initial);
  if ((await root.locator("canvas").count()) !== 1) throw new Error("FUNCTION_PANORAMA_CANVAS_MISSING");
  const proof: PanoramaProof = {
    id: tour.id,
    case_id: tour.case_id,
    source_sha256: tour.source_sha256,
    contract_sha256: tour.contract_sha256,
    scenes: [],
    transitions: [],
    controls: {},
    navigation: [],
    information: "NOT_REQUIRED",
    images: [],
  };
  for (const [index, scene] of tour.scenes.entries()) {
    await choosePanorama(page, root, tour, scene);
    proof.images.push(await snapshotPanorama(root, scene, "overview", width, artifacts, images));
    proof.scenes.push(scene.url);
    proof.controls[`${index}:pointer`] = await panoramaPointer(page, root, scene);
    proof.images.push(await snapshotPanorama(root, scene, "pointer", width, artifacts, images));
    const yaw = normalizedYaw(-scene.camera.start.pan);
    const pitch = scene.camera.start.tilt;
    const directions = [
      [normalizedYaw(yaw + 90), pitch],
      [normalizedYaw(yaw + 180), pitch],
      [normalizedYaw(yaw - 90), pitch],
      [yaw, scene.camera.min.tilt],
      [yaw, scene.camera.max.tilt],
    ];
    for (const [direction, target] of directions.entries()) {
      if (scene.control.lockedmouse !== "1") await aimPanorama(page, root, scene, target[0], target[1]);
      proof.images.push(await snapshotPanorama(root, scene, `direction-${direction}`, width, artifacts, images));
    }
    await panoramaZoom(root, scene, true);
    proof.controls[`${index}:minimum`] = String((await panoramaPosition(root, scene)).fov);
    proof.images.push(await snapshotPanorama(root, scene, "zoom-min", width, artifacts, images));
    await panoramaZoom(root, scene, false);
    proof.controls[`${index}:maximum`] = String((await panoramaPosition(root, scene)).fov);
    proof.images.push(await snapshotPanorama(root, scene, "zoom-max", width, artifacts, images));
    await choosePanorama(page, root, tour, scene);
    proof.controls[`${index}:keyboard`] = await panoramaKeyboard(page, root, scene);
    proof.images.push(await snapshotPanorama(root, scene, "keyboard", width, artifacts, images));
    await choosePanorama(page, root, tour, scene);
    proof.controls[`${index}:wheel`] = await panoramaWheel(page, root, scene);
    proof.images.push(await snapshotPanorama(root, scene, "wheel", width, artifacts, images));
  }
  for (const scene of tour.scenes) {
    for (const [index, hotspot] of scene.hotspots.entries()) {
      await choosePanorama(page, root, tour, scene);
      const interaction = await panoramaHotspot(page, root, scene, index);
      await waitPanorama(root, hotspot.scene);
      const target = tour.scenes.find((candidate) => candidate.url === hotspot.scene);
      if (!target) throw new Error("FUNCTION_PANORAMA_HOTSPOT_TARGET");
      proof.transitions.push({ scene: scene.url, index, target: hotspot.scene, interaction });
      proof.images.push(await snapshotPanorama(root, target, `transition-${proof.transitions.length - 1}`, width, artifacts, images));
    }
  }
  proof.information = await panoramaInformation(root, tour, images);
  proof.navigation = await panoramaNavigation(page, root, tour);
  await panoramaFullscreen(page, root);
  proof.controls.fullscreen = "PASSED";
  const initial = tour.scenes.find((scene) => scene.url === tour.initial);
  if (!initial) throw new Error("FUNCTION_PANORAMA_INITIAL_MISSING");
  await choosePanorama(page, root, tour, initial);
  return proof;
}
