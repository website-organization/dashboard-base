import { constants } from "node:fs";
import { open } from "node:fs/promises";
import { createHash } from "node:crypto";
import { join } from "node:path";
import { digest, record, string } from "./function-values.js";
import { bookletTargets } from "./original-booklet-targets.js";
import { originalCatalogTargets } from "./original-catalog-payload.js";
import type { OriginalAuditPayload, OriginalAuditTask, OriginalResource } from "./original-types.js";

export function originalAuditTask(value: unknown, id: string): OriginalAuditTask {
  const task = record(value);
  if (Object.keys(task).sort().join() !== "build_id,expires_at,id,kind,page_index,payload_sha256" || task.kind !== "original-audit")
    throw new Error("ORIGINAL_TASK_FIELDS");
  if (task.id !== id || !/^[a-f0-9]{32}$/.test(id) || !digest(task.payload_sha256)) throw new Error("ORIGINAL_TASK_IDENTITY");
  if (typeof task.build_id !== "number" || !Number.isSafeInteger(task.build_id) || task.build_id < 1) throw new Error("ORIGINAL_TASK_BUILD");
  if (typeof task.page_index !== "number" || !Number.isSafeInteger(task.page_index) || task.page_index < 0 || task.page_index >= 512)
    throw new Error("ORIGINAL_TASK_PAGE");
  const expiry = string(task.expires_at, 100) ? Date.parse(task.expires_at) : NaN;
  if (!Number.isFinite(expiry) || expiry <= Date.now() || expiry > Date.now() + 900_000) throw new Error("ORIGINAL_TASK_EXPIRED");
  return task as unknown as OriginalAuditTask;
}

export async function originalFile(path: string, owner: number, maximum: number, expected?: string): Promise<Buffer> {
  const file = await open(path, constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK);
  try {
    const attributes = await file.stat();
    if (!attributes.isFile() || attributes.uid !== owner || (attributes.mode & 0o777) !== 0o640 || attributes.size > maximum)
      throw new Error("ORIGINAL_FILE_INVALID");
    const content = await file.readFile();
    if (content.byteLength !== attributes.size || (expected && createHash("sha256").update(content).digest("hex") !== expected))
      throw new Error("ORIGINAL_FILE_CHANGED");
    return content;
  } finally {
    await file.close();
  }
}

function publicAddress(value: unknown): value is string {
  if (!string(value, 4096)) return false;
  const url = new URL(value);
  return ["http:", "https:"].includes(url.protocol) && !url.username && !url.password && !url.hash;
}

export async function originalPayload(directory: string, task: OriginalAuditTask, owner: number): Promise<OriginalAuditPayload> {
  const content = await originalFile(join(directory, task.id + ".functions"), owner, 1_048_576, task.payload_sha256);
  const payload = record(JSON.parse(content.toString("utf8")) as unknown);
  if (
    Object.keys(payload)
      .filter(
        (key) => !["catalogs", "models", "booklet_pages", "booklet_actions", "map_frame_url", "interaction_resume", "capture_scope"].includes(key),
      )
      .sort()
      .join() !== "aliases,archive_id,document_sha256,manifest_sha256,source_sha256,url"
  )
    throw new Error("ORIGINAL_PAYLOAD_FIELDS");
  if (!digest(payload.source_sha256) || !digest(payload.document_sha256) || !digest(payload.manifest_sha256))
    throw new Error("ORIGINAL_PAYLOAD_DIGEST");
  if (!string(payload.archive_id, 32) || !/^[a-f0-9]{32}$/.test(payload.archive_id) || !publicAddress(payload.url))
    throw new Error("ORIGINAL_PAYLOAD_SCOPE");
  if (!Array.isArray(payload.aliases) || payload.aliases.length > 2048 || !payload.aliases.every(publicAddress))
    throw new Error("ORIGINAL_PAYLOAD_ALIASES");
  if ("interaction_resume" in payload) {
    const resumes = record(payload.interaction_resume);
    for (const [width, value] of Object.entries(resumes)) {
      const resume = record(value);
      if (!["1440", "390"].includes(width) || !digest(resume.previous_sha256) || !Array.isArray(resume.continuation))
        throw new Error("ORIGINAL_INTERACTION_RESUME");
    }
  }
  if ("capture_scope" in payload && payload.capture_scope !== "FUNCTION_INTENT") throw new Error("ORIGINAL_CAPTURE_SCOPE");
  if ("catalogs" in payload) originalCatalogTargets(payload.catalogs, payload.url);
  if ("map_frame_url" in payload && (!string(payload.map_frame_url, 4096) || payload.map_frame_url.split("#")[0] !== payload.url))
    throw new Error("ORIGINAL_PAYLOAD_MAP_MENUS");
  if ("booklet_pages" in payload) {
    const pages: unknown = payload.booklet_pages;
    const origin = new URL(payload.url).origin;
    const inScope = (url: unknown) => publicAddress(url) && new URL(url).origin === origin;
    if (!Array.isArray(pages) || !pages.length || pages.length > 2048 || !pages.every(inScope)) throw new Error("ORIGINAL_BOOKLET_PAGES");
  }
  if ("booklet_actions" in payload) {
    if (!Array.isArray(payload.booklet_pages)) throw new Error("ORIGINAL_BOOKLET_PAGES");
    bookletTargets(payload.booklet_actions, payload.booklet_pages.length);
  }
  if ("models" in payload) {
    if (!Array.isArray(payload.models) || !payload.models.length || payload.models.length > 32) throw new Error("ORIGINAL_MODEL_COUNT");
    for (const value of payload.models) {
      const item = record(value);
      if (Object.keys(item).sort().join() !== "sha256,url" || !publicAddress(item.url) || !digest(item.sha256)) throw new Error("ORIGINAL_MODEL");
      const url = new URL(item.url);
      if (url.origin !== new URL(payload.url).origin || !url.pathname.toLowerCase().endsWith(".glb")) throw new Error("ORIGINAL_MODEL_ORIGIN");
    }
  }
  return payload as unknown as OriginalAuditPayload;
}

export function originalFileLimit(url: string, sha256: string, models?: OriginalAuditPayload["models"]): number {
  return (models?.some((model) => model.url === url && model.sha256 === sha256) ? 80 : 20) * 1024 * 1024;
}

export function originalResources(value: unknown, source: string, models?: OriginalAuditPayload["models"]): OriginalResource[] {
  const manifest = record(value);
  if (Object.keys(manifest).sort().join() !== "policy,resources,source_sha256" || manifest.policy !== 1 || manifest.source_sha256 !== source)
    throw new Error("ORIGINAL_MANIFEST_SCOPE");
  if (!Array.isArray(manifest.resources) || !manifest.resources.length || manifest.resources.length > 2048)
    throw new Error("ORIGINAL_MANIFEST_COUNT");
  let total = 0;
  for (const value of manifest.resources) {
    const entry = record(value);
    if (Object.keys(entry).sort().join() !== "content_type,final_url,sha256,size,url") throw new Error("ORIGINAL_RESOURCE_FIELDS");
    if (!publicAddress(entry.url) || !publicAddress(entry.final_url) || !digest(entry.sha256) || !string(entry.content_type, 256, true))
      throw new Error("ORIGINAL_RESOURCE_SCOPE");
    const limit = originalFileLimit(entry.url, entry.sha256, models);
    if (typeof entry.size !== "number" || !Number.isSafeInteger(entry.size) || entry.size < 0 || entry.size > limit)
      throw new Error("ORIGINAL_RESOURCE_SIZE");
    total += entry.size;
  }
  if (total > 512 * 1024 * 1024) throw new Error("ORIGINAL_MANIFEST_SIZE");
  return manifest.resources as OriginalResource[];
}
