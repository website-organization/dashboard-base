import { digest, record, string } from "./function-values.js";
import type { PanoramaContract } from "./panorama-types.js";

export function panoramaLoadingRequirement(value: unknown): NonNullable<PanoramaContract["loading"]> {
  const entry = record(value);
  const fields = ["label", "policy", "script_sha256", "script_url"];
  if (entry.policy === 2) fields.push("original_label", "language", "localization_sha256");
  if (Object.keys(entry).sort().join() !== fields.sort().join() || (entry.policy !== 1 && entry.policy !== 2))
    throw new Error("FUNCTION_PANORAMA_LOADING_FIELDS");
  if (!string(entry.label, 100) || !string(entry.script_url, 4096) || !digest(entry.script_sha256))
    throw new Error("FUNCTION_PANORAMA_LOADING_SOURCE");
  const address = new URL(entry.script_url);
  if (!["http:", "https:"].includes(address.protocol) || address.username || address.password) throw new Error("FUNCTION_PANORAMA_LOADING_SOURCE");
  const source = { label: entry.label, script_url: entry.script_url, script_sha256: entry.script_sha256 };
  if (entry.policy === 1) return { policy: 1, ...source };
  if (!string(entry.original_label, 100) || !string(entry.language, 10) || !digest(entry.localization_sha256))
    throw new Error("FUNCTION_PANORAMA_LOADING_LOCALIZATION");
  return { policy: 2, ...source, original_label: entry.original_label, language: entry.language, localization_sha256: entry.localization_sha256 };
}
