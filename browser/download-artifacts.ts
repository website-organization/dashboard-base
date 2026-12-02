import { createHash } from "node:crypto";
import { lstat, open, rename, unlink } from "node:fs/promises";
import { join } from "node:path";
import type { Readable } from "node:stream";

export class FunctionDownloadArtifacts {
  private sequence = 0;
  private total = 0;

  constructor(
    private directory: string,
    private identifier: string,
    private maximum: number | null = 256,
  ) {
    if (!/^[a-f0-9]{32}$/.test(identifier)) throw new Error("FUNCTION_DOWNLOAD_ARTIFACT_ID");
  }

  async write(width: number, stream: Readable): Promise<{ file: string; sha256: string; bytes: number }> {
    if (![1440, 390].includes(width) || (this.maximum !== null && this.sequence >= this.maximum)) throw new Error("FUNCTION_DOWNLOAD_ARTIFACT_LIMIT");
    const file = `${this.identifier}-${width}-download-${String(this.sequence++).padStart(3, "0")}.bin`;
    const target = join(this.directory, file);
    const temporary = target + ".partial";
    for (const path of [target, temporary]) {
      const previous = await lstat(path).catch((error: unknown) => {
        if (!(error instanceof Error) || !("code" in error) || error.code !== "ENOENT") throw error;
        return null;
      });
      if (previous && (!previous.isFile() || previous.isSymbolicLink() || previous.uid !== process.getuid?.()))
        throw new Error("FUNCTION_DOWNLOAD_ARTIFACT_OWNER");
      if (previous && path === temporary) await unlink(path);
    }
    const output = await open(temporary, "wx", 0o640);
    await output.chmod(0o640);
    const digest = createHash("sha256");
    let bytes = 0;
    try {
      for await (const chunk of stream as AsyncIterable<unknown>) {
        if (!Buffer.isBuffer(chunk)) throw new Error("FUNCTION_DOWNLOAD_STREAM");
        bytes += chunk.byteLength;
        this.total += chunk.byteLength;
        if (bytes > 20 * 1024 * 1024 || this.total > 256 * 1024 * 1024) throw new Error("FUNCTION_DOWNLOAD_ARTIFACT_LIMIT");
        digest.update(chunk);
        let offset = 0;
        while (offset < chunk.byteLength) {
          const { bytesWritten } = await output.write(chunk, offset, chunk.byteLength - offset);
          if (!bytesWritten) throw new Error("FUNCTION_DOWNLOAD_ARTIFACT_WRITE");
          offset += bytesWritten;
        }
      }
      if (!bytes) throw new Error("FUNCTION_DOWNLOAD_EMPTY");
      await output.sync();
    } catch (error) {
      await unlink(temporary).catch(() => undefined);
      throw error;
    } finally {
      await output.close();
    }
    await rename(temporary, target);
    return { file, sha256: digest.digest("hex"), bytes };
  }
}
