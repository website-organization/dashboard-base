import type { FunctionCase } from "./function-types.js";
import type { FunctionDownloadContract } from "./download-types.js";
import { digest, record, string } from "./function-values.js";

export function downloadContract(value: unknown): FunctionDownloadContract {
  const contract = record(value);
  if (Object.keys(contract).sort().join() !== "bytes,case_id,contract_sha256,filename,id,path,sha256,source_url")
    throw new Error("FUNCTION_DOWNLOAD_CONTRACT_FIELDS");
  if (!string(contract.id, 100) || !/^(?:p[0-9]{1,3}:control[0-9]{1,5}|change:[a-z0-9][a-z0-9_-]{0,63})$/.test(contract.id))
    throw new Error("FUNCTION_DOWNLOAD_ID");
  if (!string(contract.case_id, 64) || !/^[a-z0-9][a-z0-9_-]{0,63}$/.test(contract.case_id)) throw new Error("FUNCTION_DOWNLOAD_CASE");
  if (!string(contract.source_url, 4096) || !/^https?:\/\//.test(contract.source_url)) throw new Error("FUNCTION_DOWNLOAD_SOURCE");
  const extensions = "png|jpe?g|webp|gif|ico|woff2|mp4|svgz|avif|webm|ogg|wav|mp3|pdf|html|zip|docx?|xlsx?|pptx?|odt|ods|odp|rtf|csv|bin";
  const segment = "[A-Za-z0-9][A-Za-z0-9_.-]*";
  if (
    !string(contract.path, 150) ||
    !new RegExp(`^${segment}(?:/${segment})*\\.(?:${extensions})$`, "i").test(contract.path) ||
    contract.path.split("/").some((part) => !part || part === "." || part === "..")
  )
    throw new Error("FUNCTION_DOWNLOAD_PATH");
  if (!digest(contract.sha256) || !digest(contract.contract_sha256)) throw new Error("FUNCTION_DOWNLOAD_IDENTITY");
  if (typeof contract.bytes !== "number" || !Number.isSafeInteger(contract.bytes) || contract.bytes < 1 || contract.bytes > 20 * 1024 * 1024)
    throw new Error("FUNCTION_DOWNLOAD_BYTES");
  if (
    !string(contract.filename, 240) ||
    [".", ".."].includes(contract.filename) ||
    [...contract.filename].some((character) => "/\\".includes(character) || character.charCodeAt(0) < 32 || character.charCodeAt(0) === 127)
  )
    throw new Error("FUNCTION_DOWNLOAD_FILENAME");
  return contract as unknown as FunctionDownloadContract;
}

export function functionDownloads(value: unknown, cases: FunctionCase[]): FunctionDownloadContract[] {
  const required = cases.flatMap((scenario) =>
    scenario.steps.filter((step) => step.kind === "download").map((step) => ({ id: step.value, case_id: scenario.id })),
  );
  if (!Array.isArray(value) || value.length < 1 || value.length > 128 || value.length !== required.length)
    throw new Error("FUNCTION_DOWNLOAD_PLAN_SCOPE");
  const contracts = value.map(downloadContract);
  if (
    new Set(contracts.map((contract) => contract.id)).size !== contracts.length ||
    contracts.some((contract) => !required.some((entry) => entry.id === contract.id && entry.case_id === contract.case_id))
  )
    throw new Error("FUNCTION_DOWNLOAD_PLAN_BINDING");
  return contracts;
}
