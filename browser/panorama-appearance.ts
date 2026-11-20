import { digest, record } from "./function-values.js";
import type { PanoramaSceneContract } from "./panorama-types.js";

export function panoramaAppearance(value: unknown): PanoramaSceneContract["hotspots"][number]["appearance"] {
  if (value === null) return null;
  const image = record(value);
  if (Object.keys(image).sort().join() !== "height,sha256,width" || !digest(image.sha256)) throw new Error("FUNCTION_PANORAMA_HOTSPOT_APPEARANCE");
  for (const key of ["width", "height"])
    if (typeof image[key] !== "number" || !Number.isInteger(image[key]) || image[key] < 1 || image[key] > 4096)
      throw new Error("FUNCTION_PANORAMA_HOTSPOT_APPEARANCE_SIZE");
  return image as unknown as NonNullable<PanoramaSceneContract["hotspots"][number]["appearance"]>;
}
