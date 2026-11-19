import type { Locator, Page } from "playwright";
import type { FunctionDownloadArtifacts } from "./download-artifacts.js";
import type { FunctionDownloadContract, FunctionDownloadProof } from "./download-types.js";

export async function executeFunctionDownload(
  page: Page,
  target: Locator,
  contract: FunctionDownloadContract,
  width: number,
  artifacts: FunctionDownloadArtifacts,
): Promise<FunctionDownloadProof> {
  const destination = new URL(contract.path, new URL(page.url()).origin + "/");
  const actual = await target.evaluate((node) => (node.tagName === "A" ? node.getAttribute("href") : null));
  if (!actual || new URL(actual, page.url()).href !== destination.href) throw new Error("FUNCTION_DOWNLOAD_DESTINATION");
  const [download] = await Promise.all([page.waitForEvent("download", { timeout: 15_000 }), target.click()]);
  try {
    if (download.url() !== destination.href) throw new Error("FUNCTION_DOWNLOAD_DESTINATION");
    if (download.suggestedFilename() !== contract.filename) throw new Error("FUNCTION_DOWNLOAD_FILENAME_MISMATCH");
    if (await download.failure()) throw new Error("FUNCTION_DOWNLOAD_FAILED");
    const stream = await download.createReadStream();
    if (!stream) throw new Error("FUNCTION_DOWNLOAD_STREAM");
    const result = await artifacts.write(width, stream);
    if (result.sha256 !== contract.sha256 || result.bytes !== contract.bytes) throw new Error("FUNCTION_DOWNLOAD_CONTENT_MISMATCH");
    return {
      id: contract.id,
      case_id: contract.case_id,
      contract_sha256: contract.contract_sha256,
      ...result,
      filename: download.suggestedFilename(),
    };
  } finally {
    await download.cancel().catch(() => undefined);
    await download.delete().catch(() => undefined);
  }
}
