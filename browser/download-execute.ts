import type { Download, Locator, Page } from "playwright";
import type { FunctionDownloadArtifacts } from "./download-artifacts.js";
import type { FunctionDownloadContract, FunctionDownloadProof } from "./download-types.js";
import type { InspectionDiagnostic } from "./inspection-diagnostics.js";

export async function executeFunctionDownload(
  page: Page,
  target: Locator,
  contract: FunctionDownloadContract,
  width: number,
  artifacts: FunctionDownloadArtifacts,
  observe?: (proof: FunctionDownloadProof) => void,
  diagnose?: (diagnostic: InspectionDiagnostic) => void,
): Promise<FunctionDownloadProof> {
  const destination = new URL(contract.path, new URL(page.url()).origin + "/");
  let download: Download | undefined;
  let stage = "destination";
  let browserFailure: string | null = null;
  try {
    const actual = await target.evaluate((node) => (node.tagName === "A" ? node.getAttribute("href") : null));
    if (!actual || new URL(actual, page.url()).href !== destination.href) throw new Error("FUNCTION_DOWNLOAD_DESTINATION");
    stage = "download-event";
    [download] = await Promise.all([page.waitForEvent("download", { timeout: 15_000 }), target.click()]);
    if (download.url() !== destination.href) throw new Error("FUNCTION_DOWNLOAD_DESTINATION");
    stage = "download-transfer";
    browserFailure = await download.failure();
    if (browserFailure) throw new Error("FUNCTION_DOWNLOAD_FAILED");
    stage = "download-stream";
    const stream = await download.createReadStream();
    if (!stream) throw new Error("FUNCTION_DOWNLOAD_STREAM");
    const result = await artifacts.write(width, stream);
    const proof = {
      id: contract.id,
      case_id: contract.case_id,
      contract_sha256: contract.contract_sha256,
      ...result,
      filename: download.suggestedFilename(),
    };
    observe?.(proof);
    stage = "download-comparison";
    if (proof.filename !== contract.filename) throw new Error("FUNCTION_DOWNLOAD_FILENAME_MISMATCH");
    if (result.sha256 !== contract.sha256 || result.bytes !== contract.bytes) throw new Error("FUNCTION_DOWNLOAD_CONTENT_MISMATCH");
    return proof;
  } catch (error) {
    const reason = error instanceof Error ? error.message : String(error);
    diagnose?.({
      code: /^FUNCTION_[A-Z_]{1,60}$/.test(reason) ? reason : "FUNCTION_DOWNLOAD_FAILED",
      url: download?.url() ?? destination.href,
      message: JSON.stringify({
        case_id: contract.case_id,
        stage,
        reason,
        browser_failure: browserFailure,
        actual_filename: download?.suggestedFilename() ?? null,
        expected_filename: contract.filename,
        expected_bytes: contract.bytes,
        expected_sha256: contract.sha256,
      }),
    });
    throw error;
  } finally {
    await download?.cancel().catch(() => undefined);
    await download?.delete().catch(() => undefined);
  }
}
