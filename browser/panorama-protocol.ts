import { digest, record, string } from "./function-values.js";
import type { PanoramaContract, PanoramaPosition, PanoramaSceneContract } from "./panorama-types.js";
import { panoramaAppearance } from "./panorama-appearance.js";
import { panoramaLoadingRequirement } from "./panorama-loading-protocol.js";

function position(value: unknown): PanoramaPosition {
  const entry = record(value);
  if (Object.keys(entry).sort().join() !== "fov,pan,tilt") throw new Error("FUNCTION_PANORAMA_CAMERA_FIELDS");
  for (const [key, limit] of [
    ["pan", 360],
    ["tilt", 90],
    ["fov", 180],
  ] as const) {
    const number = entry[key];
    if (typeof number !== "number" || !Number.isFinite(number) || Math.abs(number) > limit || (key === "fov" && number < 1))
      throw new Error("FUNCTION_PANORAMA_CAMERA_RANGE");
  }
  return entry as unknown as PanoramaPosition;
}

function sourceAddress(value: unknown): value is string {
  if (!string(value, 4096)) return false;
  const address = new URL(value);
  return ["http:", "https:"].includes(address.protocol) && !address.username && !address.password;
}

function flags(value: unknown): Record<string, string> {
  const entries = record(value);
  if (Object.keys(entries).length > 32 || Object.entries(entries).some(([key, entry]) => !string(key, 64) || !string(entry, 128, true)))
    throw new Error("FUNCTION_PANORAMA_FLAGS");
  return entries as Record<string, string>;
}

function scene(value: unknown): PanoramaSceneContract {
  const entry = record(value);
  if (Object.keys(entry).sort().join() !== "autorotate,camera,control,faces,fov_mode,hotspots,url" || !sourceAddress(entry.url))
    throw new Error("FUNCTION_PANORAMA_SCENE_FIELDS");
  const camera = record(entry.camera);
  if (Object.keys(camera).sort().join() !== "max,min,start") throw new Error("FUNCTION_PANORAMA_CAMERA");
  const positions = { start: position(camera.start), min: position(camera.min), max: position(camera.max) };
  for (const key of ["tilt", "fov"] as const)
    if (!(positions.min[key] <= positions.start[key] && positions.start[key] <= positions.max[key]))
      throw new Error("FUNCTION_PANORAMA_CAMERA_ORDER");
  if (typeof entry.fov_mode !== "number" || !Number.isInteger(entry.fov_mode) || entry.fov_mode < 0 || entry.fov_mode > 3)
    throw new Error("FUNCTION_PANORAMA_FOV_MODE");
  if (!Array.isArray(entry.faces) || entry.faces.length !== 6 || !entry.faces.every(digest)) throw new Error("FUNCTION_PANORAMA_FACES");
  if (!Array.isArray(entry.hotspots) || entry.hotspots.length > 128) throw new Error("FUNCTION_PANORAMA_HOTSPOTS");
  const hotspots = entry.hotspots.map((value: unknown) => {
    const hotspot = record(value);
    if (Object.keys(hotspot).sort().join() !== "appearance,pan,scene,tilt" || !sourceAddress(hotspot.scene))
      throw new Error("FUNCTION_PANORAMA_HOTSPOT");
    position({ pan: hotspot.pan, tilt: hotspot.tilt, fov: 60 });
    return { ...(hotspot as unknown as PanoramaSceneContract["hotspots"][number]), appearance: panoramaAppearance(hotspot.appearance) };
  });
  return {
    url: entry.url,
    camera: positions,
    fov_mode: entry.fov_mode,
    faces: entry.faces,
    control: flags(entry.control),
    autorotate: flags(entry.autorotate),
    hotspots,
  };
}

export function panoramaContract(value: unknown): PanoramaContract {
  const entry = record(value);
  const fields = ["case_id", "contract_sha256", "id", "information", "initial", "navigation", "provenance", "scenes", "source_sha256"];
  if ("loading" in entry) fields.push("loading");
  if (Object.keys(entry).sort().join() !== fields.sort().join()) throw new Error("FUNCTION_PANORAMA_FIELDS");
  if (!string(entry.id, 64) || !/^p[0-9]{1,3}:panorama[0-9]{1,3}$/.test(entry.id) || !string(entry.case_id, 64))
    throw new Error("FUNCTION_PANORAMA_ID");
  if (!digest(entry.source_sha256) || !digest(entry.contract_sha256) || !sourceAddress(entry.initial)) throw new Error("FUNCTION_PANORAMA_IDENTITY");
  if (!Array.isArray(entry.scenes) || entry.scenes.length < 1 || entry.scenes.length > 64) throw new Error("FUNCTION_PANORAMA_SCENES");
  const scenes = entry.scenes.map(scene);
  const identifiers = new Set(scenes.map((scene) => scene.url));
  if (
    identifiers.size !== scenes.length ||
    !identifiers.has(entry.initial) ||
    scenes.some((scene) => scene.hotspots.some((spot) => !identifiers.has(spot.scene)))
  )
    throw new Error("FUNCTION_PANORAMA_TARGETS");
  if (!Array.isArray(entry.navigation) || entry.navigation.length > 128) throw new Error("FUNCTION_PANORAMA_NAVIGATION");
  const navigation = entry.navigation.map((value: unknown) => {
    const link = record(value);
    if (Object.keys(link).sort().join() !== "label,scene,url" || !string(link.label, 512, true)) throw new Error("FUNCTION_PANORAMA_LINK");
    if (link.scene !== null ? !string(link.scene, 4096) || !identifiers.has(link.scene) || link.url !== null : !sourceAddress(link.url))
      throw new Error("FUNCTION_PANORAMA_LINK_TARGET");
    return link as unknown as PanoramaContract["navigation"][number];
  });
  const information = record(entry.information);
  if (
    Object.keys(information).sort().join() !== "images,links,texts" ||
    !Array.isArray(information.texts) ||
    information.texts.length > 128 ||
    !information.texts.every((value): value is string => string(value, 300)) ||
    !Array.isArray(information.images) ||
    information.images.length > 16 ||
    !information.images.every(digest) ||
    !Array.isArray(information.links) ||
    information.links.length > 16
  )
    throw new Error("FUNCTION_PANORAMA_INFORMATION");
  const informationLinks = information.links.map((value: unknown) => {
    const link = record(value);
    if (Object.keys(link).sort().join() !== "text,url" || !string(link.text, 300) || !sourceAddress(link.url))
      throw new Error("FUNCTION_PANORAMA_INFORMATION_LINK");
    return { text: link.text, url: link.url };
  });
  const provenance = record(entry.provenance);
  if (
    Object.keys(provenance).sort().join() !== "links,texts" ||
    !Array.isArray(provenance.texts) ||
    provenance.texts.length > 16 ||
    !provenance.texts.every((text): text is string => string(text, 300)) ||
    !Array.isArray(provenance.links) ||
    provenance.links.length > 16
  )
    throw new Error("FUNCTION_PANORAMA_PROVENANCE");
  const provenanceLinks = provenance.links.map((value: unknown) => {
    const link = record(value);
    if (Object.keys(link).sort().join() !== "text,url" || !string(link.text, 300) || !sourceAddress(link.url))
      throw new Error("FUNCTION_PANORAMA_PROVENANCE_LINK");
    return { text: link.text, url: link.url };
  });
  return {
    id: entry.id,
    case_id: entry.case_id,
    source_sha256: entry.source_sha256,
    contract_sha256: entry.contract_sha256,
    initial: entry.initial,
    scenes,
    navigation,
    information: { texts: information.texts, images: information.images, links: informationLinks },
    provenance: { texts: provenance.texts, links: provenanceLinks },
    ...("loading" in entry ? { loading: panoramaLoadingRequirement(entry.loading) } : {}),
  };
}
