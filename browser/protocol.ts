import type { SoftwareVersion } from "./software-versions.js";
import { contentChecks, type ContentChecks } from "./content-checks.js";

export const slugs = ["target-mock-site-01", "target-mock-site-02", "target-mock-site-03"] as const;
export const operations = ["preview", "review", "updated-preview", "accept", "order", "domain", "update", "reply", "live", "updated-live"] as const;

export interface BrowserTask {
  id: string;
  runId: string;
  caseId: number;
  slug: (typeof slugs)[number];
  operation: (typeof operations)[number];
  customerCode: string;
  reviewToken: string | null;
  version: string;
  expiresAt: string;
  videoRequired?: true;
  contentChecks?: ContentChecks;
  replyTo?: number;
}

export interface BrowserProof {
  software_versions?: SoftwareVersion[];
  id: string;
  runId: string;
  caseId: number;
  operation: BrowserTask["operation"];
  version: string;
  status: "PASSED" | "FAILED";
  checkedAt: string;
  checks: string[];
  images: { name: string; content: string }[];
  error: string | null;
}

export function browserTask(value: unknown, id: string): BrowserTask {
  if (typeof value !== "object" || value === null || Array.isArray(value)) throw new Error("TASK_INVALID");
  const record = value as Record<string, unknown>;
  const fields = "caseId,customerCode,expiresAt,id,operation,reviewToken,runId,slug,version";
  const keys = Object.keys(record)
    .filter((key) => !["contentChecks", "replyTo"].includes(key))
    .sort()
    .join();
  if (![fields, fields + ",videoRequired"].includes(keys)) throw new Error("TASK_FIELDS");
  if ("contentChecks" in record) {
    if (record.slug !== "target-mock-site-03" || !["review", "live"].includes(String(record.operation))) throw new Error("CONTENT_CHECKS_SCOPE");
    contentChecks(record.contentChecks);
  }
  if ("videoRequired" in record && record.videoRequired !== true) throw new Error("TASK_VIDEO_VERSION");
  if (record.operation === "reply") {
    if (
      record.slug !== "target-mock-site-03" ||
      !Number.isSafeInteger(record.replyTo) ||
      Number(record.replyTo) < 1 ||
      Number(record.replyTo) > 2_147_483_647
    )
      throw new Error("TASK_REPLY_SCOPE");
  } else if ("replyTo" in record) throw new Error("TASK_REPLY_SCOPE");
  if (record.id !== id || !/^[a-f0-9]{32}$/.test(id)) throw new Error("TASK_ID");
  if (typeof record.runId !== "string" || !/^[a-f0-9]{32}$/.test(record.runId)) throw new Error("TASK_RUN");
  if (typeof record.caseId !== "number" || !Number.isSafeInteger(record.caseId) || record.caseId < 1) throw new Error("TASK_CASE");
  if (!slugs.some((slug) => slug === record.slug) || !operations.some((operation) => operation === record.operation)) throw new Error("TASK_SCOPE");
  if (typeof record.customerCode !== "string" || !/^[A-Za-z0-9_-]{10}$/.test(record.customerCode)) throw new Error("TASK_CUSTOMER");
  if (
    record.operation === "preview" || record.operation === "review"
      ? typeof record.reviewToken !== "string" || !/^[a-f0-9]{64}$/.test(record.reviewToken)
      : record.reviewToken !== null
  )
    throw new Error("TASK_REVIEW_SCOPE");
  if (typeof record.version !== "string" || !/^[1-9][0-9]*:[a-f0-9]{40}:[1-9][0-9]*$/.test(record.version)) throw new Error("TASK_VERSION");
  if (typeof record.expiresAt !== "string") throw new Error("TASK_EXPIRY");
  const expiry = Date.parse(record.expiresAt);
  if (!Number.isFinite(expiry) || expiry <= Date.now() || expiry > Date.now() + 600_000) throw new Error("TASK_EXPIRED");
  return record as unknown as BrowserTask;
}
