import { createHash } from "node:crypto";
import { lstat, rename, unlink, writeFile } from "node:fs/promises";
import { join } from "node:path";

export class PanoramaArtifacts {
  private sequence = 0;
  private total = 0;

  constructor(
    private directory: string,
    private identifier: string,
  ) {
    if (!/^[a-f0-9]{32}$/.test(identifier)) throw new Error("FUNCTION_PANORAMA_ARTIFACT_ID");
  }

  async write(width: number, content: Buffer, maximumBytes = 1_048_576): Promise<{ file: string; sha256: string; bytes: number }> {
    if (![1_048_576, 4_194_304].includes(maximumBytes)) throw new Error("FUNCTION_PANORAMA_ARTIFACT_BOUND");
    if (![1440, 390].includes(width) || content.byteLength < 1 || content.byteLength > maximumBytes || this.sequence >= 256)
      throw new Error("FUNCTION_PANORAMA_ARTIFACT_LIMIT");
    this.total += content.byteLength;
    if (this.total > 24 * 1024 * 1024) throw new Error("FUNCTION_PANORAMA_ARTIFACT_TOTAL");
    const file = `${this.identifier}-${width}-${String(this.sequence++).padStart(3, "0")}.jpg`;
    const target = join(this.directory, file);
    const temporary = target + ".partial";
    for (const path of [target, temporary]) {
      const previous = await lstat(path).catch((error: unknown) => {
        if (!(error instanceof Error) || !("code" in error) || error.code !== "ENOENT") throw error;
        return null;
      });
      if (previous && (!previous.isFile() || previous.isSymbolicLink() || previous.uid !== process.getuid?.()))
        throw new Error("FUNCTION_PANORAMA_ARTIFACT_OWNER");
      if (previous && path === temporary) await unlink(path);
    }
    await writeFile(temporary, content, { mode: 0o640, flag: "wx" });
    await rename(temporary, target);
    return { file, sha256: createHash("sha256").update(content).digest("hex"), bytes: content.byteLength };
  }
}
