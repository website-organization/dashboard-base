import { collectPanoramaCheck, PanoramaExecutionFailure } from "./panorama-failure.js";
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
  failures: string[] = [],
): Promise<Pick<PanoramaProof, "images" | "transitions">> {
  const result: Pick<PanoramaProof, "images" | "transitions"> = { images: [], transitions: [] };
  for (const scene of tour.scenes) {
    for (const [index, hotspot] of scene.hotspots.entries()) {
      await collectPanoramaCheck(failures, async () => {
        await choosePanorama(page, root, tour, scene);
        const interaction = await panoramaHotspot(page, root, scene, index, images);
        await waitPanorama(root, hotspot.scene);
        const target = tour.scenes.find((candidate) => candidate.url === hotspot.scene);
        if (!target) throw new Error("FUNCTION_PANORAMA_HOTSPOT_TARGET");
        if (target.control.lockedmouse !== "1") await stopPanoramaMotion(page, root);
        result.transitions.push({ scene: scene.url, index, target: hotspot.scene, interaction });
        result.images.push(await snapshotPanorama(root, target, `transition-${result.transitions.length - 1}`, width, artifacts, images));
      });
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
  const failures: string[] = [];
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
  };
  await collectPanoramaCheck(failures, async () => {
    await waitPanorama(root, tour.initial);
    const loading = await panoramaLoading(page, root, tour, images);
    if (loading) proof.loading = loading;
    if ((await root.locator("canvas").count()) !== 1) throw new Error("FUNCTION_PANORAMA_CANVAS_MISSING");
  });
  for (const [index, scene] of tour.scenes.entries()) {
    await collectPanoramaCheck(failures, async () => {
      await choosePanorama(page, root, tour, scene);
      proof.images.push(await snapshotPanorama(root, scene, "overview", width, artifacts, images));
      proof.scenes.push(scene.url);
    });
    await collectPanoramaCheck(failures, async () => {
      await choosePanorama(page, root, tour, scene);
      proof.controls[`${index}:pointer`] = await panoramaPointer(page, root, scene);
      proof.images.push(await snapshotPanorama(root, scene, "pointer", width, artifacts, images));
    });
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
      await collectPanoramaCheck(failures, async () => {
        await choosePanorama(page, root, tour, scene);
        if (scene.control.lockedmouse !== "1") await aimPanorama(page, root, scene, target[0], target[1]);
        proof.images.push(await snapshotPanorama(root, scene, `direction-${direction}`, width, artifacts, images));
      });
    }
    for (const minimum of [true, false]) {
      await collectPanoramaCheck(failures, async () => {
        await choosePanorama(page, root, tour, scene);
        await panoramaZoom(root, scene, minimum);
        proof.controls[`${index}:${minimum ? "minimum" : "maximum"}`] = String((await panoramaPosition(root, scene)).fov);
        proof.images.push(await snapshotPanorama(root, scene, minimum ? "zoom-min" : "zoom-max", width, artifacts, images));
      });
    }
    for (const [name, action] of [
      ["keyboard", panoramaKeyboard],
      ["wheel", panoramaWheel],
    ] as const) {
      await collectPanoramaCheck(failures, async () => {
        await choosePanorama(page, root, tour, scene);
        proof.controls[`${index}:${name}`] = await action(page, root, scene);
        proof.images.push(await snapshotPanorama(root, scene, name, width, artifacts, images));
      });
    }
  }
  const transitions = await panoramaTransitions(page, root, tour, width, artifacts, images, failures);
  proof.transitions = transitions.transitions;
  proof.images.push(...transitions.images);
  await collectPanoramaCheck(failures, async () => {
    proof.information = await panoramaInformation(root, tour, images);
  });
  await collectPanoramaCheck(failures, async () => {
    proof.provenance = await panoramaProvenance(root, tour);
  });
  await collectPanoramaCheck(failures, async () => {
    proof.navigation = await panoramaNavigation(page, root, tour);
  });
  await collectPanoramaCheck(failures, async () => {
    await panoramaFullscreen(page, root);
    proof.controls.fullscreen = "PASSED";
  });
  const initial = tour.scenes.find((scene) => scene.url === tour.initial);
  if (initial)
    await collectPanoramaCheck(failures, async () => {
      await choosePanorama(page, root, tour, initial);
    });
  else failures.push("FUNCTION_PANORAMA_INITIAL_MISSING");
  if (failures.length) throw new PanoramaExecutionFailure(proof, failures);
  return proof;
}
