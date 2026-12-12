import { constants } from "node:fs";
import type { WalkPayload } from "./view-inspection.js";
import { open } from "node:fs/promises";
import { createHash } from "node:crypto";
import { join } from "node:path";
import { functionStep } from "./function-case-protocol.js";
import type { FunctionCase } from "./function-types.js";
import { localFunctionOrigin } from "./function-task.js";
import { digest, functionPath, record, string } from "./function-values.js";
import type { FunctionDownloadContract } from "./download-types.js";
import { iterationDownloads } from "./iteration-downloads.js";
import type { FunctionFormContract } from "./form-types.js";
import { iterationForms } from "./iteration-forms.js";

export interface IterationTask {
  kind: "iteration-inspection";
  id: string;
  build_id: number;
  round: number;
  slug: string;
  origin: string;
  authorization: string;
  expires_at: string;
  payload_sha256: string;
}
export interface IterationPayload {
  scope?: "CHANGES";
  path: string;
  cases: (FunctionCase & { widths: number[] })[];
  downloads?: FunctionDownloadContract[];
  forms?: FunctionFormContract[];
}
export const inspectionStepKinds = [
  "click",
  "contextclick",
  "resize",
  "fill",
  "select",
  "check",
  "uncheck",
  "press",
  "hover",
  "drag",
  "wheel",
  "download",
  "form",
  "text",
  "value",
  "count",
  "visible",
  "hidden",
  "attribute",
  "range",
  "size",
  "url",
];

export function iterationTask(value: unknown, id: string): IterationTask {
  const task = record(value);
  if (Object.keys(task).sort().join() !== "authorization,build_id,expires_at,id,kind,origin,payload_sha256,round,slug")
    throw new Error("INSPECTION_TASK_FIELDS");
  if (task.kind !== "iteration-inspection" || task.id !== id || !/^[a-f0-9]{32}$/.test(id)) throw new Error("INSPECTION_TASK_ID");
  for (const key of ["build_id", "round"])
    if (typeof task[key] !== "number" || !Number.isSafeInteger(task[key]) || task[key] < 1) throw new Error("INSPECTION_TASK_IDENTITY");
  if (!string(task.slug, 63) || !/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(task.slug) || !string(task.origin, 300)) throw new Error("INSPECTION_TASK_SCOPE");
  const url = new URL(task.origin);
  if (url.origin !== task.origin || (!localFunctionOrigin(task.origin) && task.origin !== `https://vorschau.${task.slug}.bievjucs-websites.de`))
    throw new Error("INSPECTION_TASK_ORIGIN");
  if (!string(task.authorization, 2000) || !/^Inspection [A-Za-z0-9_.-]+$/.test(task.authorization)) throw new Error("INSPECTION_TASK_ACCESS");
  if (!digest(task.payload_sha256) || !string(task.expires_at, 100)) throw new Error("INSPECTION_TASK_IDENTITY");
  const expiry = Date.parse(task.expires_at);
  if (!Number.isFinite(expiry) || expiry <= Date.now() || expiry > Date.now() + 900_000) throw new Error("INSPECTION_TASK_EXPIRED");
  return task as unknown as IterationTask;
}

export async function readIterationPayload(directory: string, task: IterationTask, owner: number): Promise<IterationPayload | WalkPayload> {
  const file = await open(join(directory, task.id + ".functions"), constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK);
  try {
    const attributes = await file.stat();
    if (!attributes.isFile() || attributes.uid !== owner || (attributes.mode & 0o777) !== 0o640 || attributes.size < 1 || attributes.size > 1_048_576)
      throw new Error("INSPECTION_PAYLOAD_FILE");
    const content = await file.readFile();
    if (content.byteLength !== attributes.size || createHash("sha256").update(content).digest("hex") !== task.payload_sha256)
      throw new Error("INSPECTION_PAYLOAD_CHANGED");
    const raw: unknown = JSON.parse(content.toString("utf8"));
    const payload = record(raw);
    if (payload.scope === "WALK") {
      if (
        Object.keys(payload).sort().join() !== "path,scope,width" ||
        !functionPath(payload.path) ||
        (payload.width !== 390 && payload.width !== 1440)
      )
        throw new Error("INSPECTION_VIEW_SCOPE");
      return { scope: "WALK", path: payload.path, width: payload.width };
    }
    if (
      !Object.hasOwn(payload, "cases") ||
      !Object.hasOwn(payload, "path") ||
      Object.keys(payload).some((key) => !["cases", "downloads", "forms", "path", "scope"].includes(key)) ||
      (payload.scope !== undefined && payload.scope !== "CHANGES") ||
      !(functionPath(payload.path) || (payload.scope === "CHANGES" && payload.path === "/"))
    )
      throw new Error("INSPECTION_PAYLOAD_SCOPE");
    if (!Array.isArray(payload.cases) || !payload.cases.length) throw new Error("INSPECTION_CASES_MISSING");
    const path = payload.path;
    const cases = (payload.cases as unknown[]).map((value): FunctionCase & { widths: number[] } => {
      const scenario = record(value);
      if (Object.keys(scenario).sort().join() !== "description,id,path,steps,widths") throw new Error("INSPECTION_CASE_FIELDS");
      if (!string(scenario.id, 64) || !/^[a-z0-9][a-z0-9_-]{0,63}$/.test(scenario.id)) throw new Error("INSPECTION_CASE_ID");
      if (scenario.path !== path || !string(scenario.description, 1000)) throw new Error("INSPECTION_CASE_SCOPE");
      if (!Array.isArray(scenario.widths) || !scenario.widths.length || scenario.widths.some((width: unknown) => width !== 1440 && width !== 390))
        throw new Error("INSPECTION_CASE_WIDTHS");
      const widths = scenario.widths as number[];
      if (new Set(widths).size !== widths.length) throw new Error("INSPECTION_CASE_WIDTHS");
      if (!Array.isArray(scenario.steps) || !scenario.steps.length || scenario.steps.length > 48) throw new Error("INSPECTION_CASE_STEPS");
      const steps = (scenario.steps as unknown[]).map(functionStep);
      if (steps.some((step) => !inspectionStepKinds.includes(step.kind))) throw new Error("INSPECTION_STEP_KIND");
      if (!steps.some((step) => ["text", "value", "count", "visible", "hidden", "attribute", "range", "size", "frame", "url"].includes(step.kind)))
        throw new Error("INSPECTION_EXPECTATION_MISSING");
      return { id: scenario.id, description: scenario.description, path, steps, widths };
    });
    if (new Set(cases.map((scenario) => scenario.id)).size !== cases.length) throw new Error("INSPECTION_CASE_DUPLICATE");
    return {
      path,
      cases,
      downloads: iterationDownloads(payload.downloads, cases),
      forms: iterationForms(payload.forms, cases),
      ...(payload.scope === "CHANGES" ? { scope: "CHANGES" as const } : {}),
    };
  } finally {
    await file.close();
  }
}
