import { lstat, open, rename, unlink } from "node:fs/promises";
import { join } from "node:path";
import type { LeadProof } from "./lead-protocol.js";

export interface LeadProgress {
  id: string;
  jobId: number;
  checkedAt: string;
  checks: string[];
  steps: LeadProof["steps"];
  active_step: string | null;
}

export type LeadProgressReporter = (active: string | null) => Promise<void>;

export async function writeLeadProgress(directory: string, id: string, progress: LeadProgress | { id: string; started_at: string }): Promise<void> {
  if (!/^[a-f0-9]{32}$/.test(id) || progress.id !== id) throw new Error("LEAD_PROGRESS_ID");
  const content = JSON.stringify(progress);
  if (Buffer.byteLength(content) > 8192) throw new Error("LEAD_PROGRESS_SIZE");
  const temporary = join(directory, id + ".progress.partial");
  const previous = await lstat(temporary).catch((error: unknown) => {
    if (!(error instanceof Error) || !("code" in error) || error.code !== "ENOENT") throw error;
    return null;
  });
  if (previous) {
    if (!previous.isFile() || previous.isSymbolicLink() || previous.uid !== process.getuid?.()) throw new Error("LEAD_PROGRESS_FILE");
    await unlink(temporary);
  }
  const output = await open(temporary, "wx", 0o640);
  try {
    await output.writeFile(content);
    await output.chmod(0o640);
  } finally {
    await output.close();
  }
  await rename(temporary, join(directory, id + ".progress"));
}
