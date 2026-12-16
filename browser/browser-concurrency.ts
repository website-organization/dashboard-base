import { readFile } from "node:fs/promises";
import { availableParallelism, totalmem } from "node:os";

export function browserTaskCapacity(cpus: number, memory: number, configured = 64): number {
  if (!Number.isInteger(configured) || configured < 1 || configured > 64) throw new Error("BROWSER_CONCURRENCY_INVALID");
  if (!Number.isFinite(cpus) || cpus <= 0 || !Number.isFinite(memory) || memory <= 0) throw new Error("BROWSER_RESOURCES_INVALID");
  return Math.max(1, Math.min(configured, Math.floor(cpus * 2), Math.floor(memory / (256 * 1024 * 1024))));
}

export async function browserConcurrency(): Promise<number> {
  let cpus = availableParallelism();
  const quota = await readFile("/sys/fs/cgroup/cpu.max", "utf8").catch(() => "max");
  const [limit, period] = quota.trim().split(/\s+/u);
  if (limit !== "max" && Number(limit) > 0 && Number(period) > 0) cpus = Math.min(cpus, Number(limit) / Number(period));
  const constrained = process.constrainedMemory();
  const memory = constrained > 0 ? Math.min(totalmem(), constrained) : totalmem();
  return browserTaskCapacity(cpus, memory, Number(process.env.MOCK_BROWSER_CONCURRENCY ?? "64"));
}
