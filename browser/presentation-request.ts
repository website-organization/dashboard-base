import { functionPath, record } from "./function-values.js";

export interface PresentationRequest {
  policy: 1;
  paths?: string[];
}

export function presentationRequest(value: unknown, path: string): PresentationRequest {
  const request = record(value);
  const fields = Object.keys(request).sort().join();
  if (request.policy !== 1 || !["policy", "paths,policy"].includes(fields)) throw new Error("FUNCTION_PRESENTATION_POLICY");
  if (!("paths" in request)) return { policy: 1 };
  const paths = request.paths;
  if (!Array.isArray(paths) || !paths.length || paths.length > 32 || !paths.every(functionPath)) throw new Error("FUNCTION_PRESENTATION_PATHS");
  if (new Set(paths).size !== paths.length || !paths.includes(path)) throw new Error("FUNCTION_PRESENTATION_SCOPE");
  return { policy: 1, paths };
}
