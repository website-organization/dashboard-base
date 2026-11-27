import type { PanoramaProof } from "./panorama-types.js";

export class PanoramaExecutionFailure extends Error {
  constructor(
    readonly proof: PanoramaProof,
    readonly failures: string[],
  ) {
    super(failures[0] ?? "FUNCTION_PANORAMA_CHECK_FAILED");
  }
}

export async function collectPanoramaCheck(failures: string[], action: () => Promise<void>): Promise<void> {
  try {
    await action();
  } catch (error) {
    const message = error instanceof Error ? error.message : "";
    failures.push(/^FUNCTION_[A-Z_]{1,60}$/.test(message) ? message : "FUNCTION_PANORAMA_CHECK_FAILED");
  }
}
