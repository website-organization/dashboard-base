import type { Locator, Page } from "playwright";
import type { PanoramaArtifacts } from "./panorama-artifacts.js";
import { aimPanorama, normalizedYaw, panoramaPosition, snapshotPanorama, waitPanorama } from "./panorama-camera.js";
import { panoramaFullscreen, panoramaInformation, panoramaNavigation } from "./panorama-information.js";
import { choosePanorama, panoramaHotspot, panoramaKeyboard, panoramaPointer, panoramaWheel, panoramaZoom } from "./panorama-scenes.js";
import type { PanoramaContract, PanoramaProof } from "./panorama-types.js";
import { stopPanoramaMotion } from "./panorama-motion.js";
import { panoramaProvenance } from "./panorama-provenance.js";
import { panoramaLoading } from "./panorama-loading.js";

export async function panoramaTransitions(
  page: Page,
  root: Locator,
  tour: PanoramaContract,
  width: number,
  artifacts: PanoramaArtifacts,
  images: Map<string, string>,
): Promise<Pick<PanoramaProof, "images" | "transitions">> {
  const result: Pick<PanoramaProof, "images" | "transitions"> = { images: [], transitions: [] };
  for (const scene of tour.scenes) {
    for (const [index, hotspot] of scene.hotspots.entries()) {
      await choosePanorama(page, root, tour, scene);
      const interaction = await panoramaHotspot(page, root, scene, index, images);
      await waitPanorama(root, hotspot.scene);
      const target = tour.scenes.find((candidate) => candidate.url === hotspot.scene);
      if (!target) throw new Error("FUNCTION_PANORAMA_HOTSPOT_TARGET");
      if (target.control.lockedmouse !== "1") await stopPanoramaMotion(page, root);
      result.transitions.push({ scene: scene.url, index, target: hotspot.scene, interaction });
      result.images.push(await snapshotPanorama(root, target, `transition-${result.transitions.length - 1}`, width, artifacts, images));
    }
  }
  return result;
}

export async function executePanorama(
  page: Page,
  root: Locator,
  tour: PanoramaContract,
  width: number,
  artifacts: PanoramaArtifacts,
  images: Map<string, string>,
): Promise<PanoramaProof> {
  await waitPanorama(root, tour.initial);
  const loading = await panoramaLoading(page, root, tour, images);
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
    provenance: "NOT_REQUIRED",
    images: [],
    ...(loading ? { loading } : {}),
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
  const transitions = await panoramaTransitions(page, root, tour, width, artifacts, images);
  proof.transitions = transitions.transitions;
  proof.images.push(...transitions.images);
  proof.information = await panoramaInformation(root, tour, images);
  proof.provenance = await panoramaProvenance(root, tour);
  proof.navigation = await panoramaNavigation(page, root, tour);
  await panoramaFullscreen(page, root);
  proof.controls.fullscreen = "PASSED";
  const initial = tour.scenes.find((scene) => scene.url === tour.initial);
  if (!initial) throw new Error("FUNCTION_PANORAMA_INITIAL_MISSING");
  await choosePanorama(page, root, tour, initial);
  return proof;
}
