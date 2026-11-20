import { digest, record, string } from "./function-values.js";
import type { PanoramaContract } from "./panorama-types.js";

export function panoramaLoadingRequirement(value: unknown): NonNullable<PanoramaContract["loading"]> {
  const entry = record(value);
  if (Object.keys(entry).sort().join() !== "label,policy,script_sha256,script_url" || entry.policy !== 1)
    throw new Error("FUNCTION_PANORAMA_LOADING_FIELDS");
  if (!string(entry.label, 100) || !string(entry.script_url, 4096) || !digest(entry.script_sha256))
    throw new Error("FUNCTION_PANORAMA_LOADING_SOURCE");
  const address = new URL(entry.script_url);
  if (!["http:", "https:"].includes(address.protocol) || address.username || address.password) throw new Error("FUNCTION_PANORAMA_LOADING_SOURCE");
  return { policy: 1, label: entry.label, script_url: entry.script_url, script_sha256: entry.script_sha256 };
}
