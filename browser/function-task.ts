import { createHash } from "node:crypto";
import { open } from "node:fs/promises";
import { constants } from "node:fs";
import { join } from "node:path";
import { functionPlanPayload, type FunctionPlanPayload } from "./function-plan.js";
import { digest, record, string } from "./function-values.js";

export function functionExecutionMilliseconds(task: SourceFunctionTask, payload: FunctionPlanPayload, now = Date.now()): number {
  const remaining = Date.parse(task.expires_at) - now - 90_000;
  const limit = Math.min(payload.tours?.length ? 750_000 : 600_000, remaining);
  if (!Number.isFinite(limit) || limit <= 0) throw new Error("FUNCTION_TASK_EXPIRED");
  return limit;
}

export interface SourceFunctionTask {
  kind: "source-functions";
  id: string;
  build_id: number;
  page_index: number;
  slug: string;
  origin: string;
  authorization: string;
  expires_at: string;
  payload_sha256: string;
}

export function localFunctionOrigin(origin: string): boolean {
  if (process.env.WEBSITE_LOCAL_PREVIEW !== "true") return false;
  const url = new URL(origin);
  return (
    url.protocol === "https:" && url.port === "5443" && /^[a-z0-9]+(?:-[a-z0-9]+)*\.preview\.localhost$/.test(url.hostname) && url.origin === origin
  );
}

export function sourceFunctionTask(value: unknown, id: string, local = false): SourceFunctionTask {
  const task = record(value);
  const fields = "authorization,build_id,expires_at,id,kind,origin,page_index,payload_sha256,slug";
  if (Object.keys(task).sort().join() !== fields || task.kind !== "source-functions" || task.id !== id || !/^[a-f0-9]{32}$/.test(id))
    throw new Error("FUNCTION_TASK_FIELDS");
  if (typeof task.build_id !== "number" || !Number.isSafeInteger(task.build_id) || task.build_id < 1) throw new Error("FUNCTION_TASK_BUILD");
  if (typeof task.page_index !== "number" || !Number.isSafeInteger(task.page_index) || task.page_index < 0 || task.page_index >= 512)
    throw new Error("FUNCTION_TASK_PAGE");
  if (!string(task.slug, 63) || !/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(task.slug) || !string(task.origin, 300)) throw new Error("FUNCTION_TASK_SCOPE");
  const url = new URL(task.origin);
  const production = url.origin === `https://vorschau.${task.slug}.bievjucs-websites.de`;
  const development = local && ((url.protocol === "http:" && ["127.0.0.1", "localhost"].includes(url.hostname)) || localFunctionOrigin(task.origin));
  if ((!production && !development) || task.origin !== url.origin || url.username || url.password) throw new Error("FUNCTION_TASK_ORIGIN");
  if (!string(task.authorization, 2000) || !/^Functions [A-Za-z0-9_.-]+$/.test(task.authorization)) throw new Error("FUNCTION_TASK_AUTHORIZATION");
  if (!digest(task.payload_sha256) || !string(task.expires_at, 100)) throw new Error("FUNCTION_TASK_IDENTITY");
  const expiry = Date.parse(task.expires_at);
  if (!Number.isFinite(expiry) || expiry <= Date.now() || expiry > Date.now() + 900_000) throw new Error("FUNCTION_TASK_EXPIRED");
  return task as unknown as SourceFunctionTask;
}

export async function readFunctionPayload(directory: string, task: SourceFunctionTask, owner: number): Promise<FunctionPlanPayload> {
  const file = await open(join(directory, task.id + ".functions"), constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK);
  try {
    const attributes = await file.stat();
    if (!attributes.isFile() || attributes.uid !== owner || (attributes.mode & 0o777) !== 0o640 || attributes.size < 1 || attributes.size > 1_048_576)
      throw new Error("FUNCTION_PLAN_FILE");
    const content = await file.readFile();
    if (content.byteLength !== attributes.size || createHash("sha256").update(content).digest("hex") !== task.payload_sha256)
      throw new Error("FUNCTION_PLAN_CHANGED");
    return functionPlanPayload(JSON.parse(content.toString("utf8")) as unknown);
  } finally {
    await file.close();
  }
}
