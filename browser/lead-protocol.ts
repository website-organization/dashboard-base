import type { SoftwareVersion } from "./software-versions.js";

export const leadChecks = ["desktop_draft", "desktop_saved", "mobile_saved", "mobile_undo", "mobile_resaved", "admin_processed"] as const;

export interface LeadTask {
  kind: "lead-flow";
  id: string;
  jobId: number;
  expiresAt: string;
  marker: string;
  targetIds: [number, number];
  origins: [string, string];
  users: [{ username: string; password: string }, { username: string; password: string }];
}

export interface LeadProof {
  software_versions?: SoftwareVersion[];
  id: string;
  jobId: number;
  status: "PASSED" | "FAILED";
  checkedAt: string;
  checks: string[];
  steps: { id: (typeof leadChecks)[number]; status: "PASSED" | "FAILED"; duration_ms: number }[];
  images: { name: string; content: string }[];
  error: string | null;
}

export function leadTask(value: unknown, id: string): LeadTask {
  if (typeof value !== "object" || !value || Array.isArray(value)) throw new Error("LEAD_TASK_INVALID");
  const record = value as Record<string, unknown>;
  if (Object.keys(record).sort().join() !== "expiresAt,id,jobId,kind,marker,origins,targetIds,users") throw new Error("LEAD_TASK_FIELDS");
  if (record.kind !== "lead-flow" || record.id !== id || !/^[a-f0-9]{32}$/.test(id)) throw new Error("LEAD_TASK_ID");
  if (typeof record.jobId !== "number" || !Number.isSafeInteger(record.jobId) || record.jobId < 1) throw new Error("LEAD_TASK_JOB");
  if (typeof record.marker !== "string" || !new RegExp(`^e2e-${record.jobId}-[a-f0-9]{12}$`).test(record.marker)) throw new Error("LEAD_TASK_SCOPE");
  if (!Array.isArray(record.targetIds) || record.targetIds.length !== 2 || new Set(record.targetIds).size !== 2) throw new Error("LEAD_TASK_TARGETS");
  if (record.targetIds.some((entry: unknown) => typeof entry !== "number" || !Number.isSafeInteger(entry) || entry < 1))
    throw new Error("LEAD_TASK_TARGETS");
  const origins = JSON.stringify(record.origins);
  if (
    ![
      JSON.stringify(["https://admin.bievjucs-websites.de", "https://freelancer.bievjucs-websites.de"]),
      JSON.stringify(["http://127.0.0.1:5173", "http://127.0.0.1:5174"]),
    ].includes(origins)
  )
    throw new Error("LEAD_TASK_ORIGINS");
  if (!Array.isArray(record.users) || record.users.length !== 2) throw new Error("LEAD_TASK_USERS");
  for (const [index, value] of record.users.entries()) {
    if (typeof value !== "object" || !value || Array.isArray(value)) throw new Error("LEAD_TASK_USER");
    const user = value as Record<string, unknown>;
    if (Object.keys(user).sort().join() !== "password,username" || user.username !== `${record.marker}-${index === 0 ? "admin" : "freelancer"}`)
      throw new Error("LEAD_TASK_USER_SCOPE");
    if (typeof user.password !== "string" || !/^[A-Za-z0-9_-]{32}$/.test(user.password)) throw new Error("LEAD_TASK_PASSWORD");
  }
  const expiry = typeof record.expiresAt === "string" ? Date.parse(record.expiresAt) : NaN;
  if (!Number.isFinite(expiry) || expiry <= Date.now() || expiry > Date.now() + 300_000) throw new Error("LEAD_TASK_EXPIRED");
  return record as unknown as LeadTask;
}
