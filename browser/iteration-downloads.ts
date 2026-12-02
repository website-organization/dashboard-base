import type { Locator, Page } from "playwright";
import type { FunctionCase } from "./function-types.js";
import type { FunctionDownloadContract, FunctionDownloadProof } from "./download-types.js";
import { downloadContract } from "./download-protocol.js";
import { FunctionDownloadArtifacts } from "./download-artifacts.js";
import { executeFunctionDownload } from "./download-execute.js";

export function iterationDownloads(value: unknown, cases: FunctionCase[]): FunctionDownloadContract[] {
  const required = cases.flatMap((scenario) =>
    scenario.steps
      .filter((step) => step.kind === "download")
      .map((step) => ({
        id: step.value,
        case_id: scenario.id,
      })),
  );
  const entries = value ?? [];
  if (!Array.isArray(entries) || entries.length !== required.length) throw new Error("INSPECTION_DOWNLOADS_MISSING");
  const contracts = (entries as unknown[]).map(downloadContract);
  const keys = contracts.map((entry) => entry.case_id + ":" + entry.id);
  if (new Set(keys).size !== keys.length || contracts.some((entry) => !required.some((own) => own.id === entry.id && own.case_id === entry.case_id)))
    throw new Error("INSPECTION_DOWNLOADS_SCOPE");
  return contracts;
}

export class IterationDownloads {
  readonly proofs: FunctionDownloadProof[] = [];
  private readonly artifacts: FunctionDownloadArtifacts;

  constructor(
    private readonly contracts: FunctionDownloadContract[],
    directory: string,
    identifier: string,
    private readonly width: number,
  ) {
    this.artifacts = new FunctionDownloadArtifacts(directory, identifier, null);
  }

  paths(): string[] {
    return this.contracts.map((entry) => entry.path);
  }

  async perform(page: Page, target: Locator, identifier: string, caseId: string): Promise<void> {
    const contract = this.contracts.find((entry) => entry.id === identifier && entry.case_id === caseId);
    if (!contract || this.proofs.some((entry) => entry.id === identifier && entry.case_id === caseId))
      throw new Error("FUNCTION_DOWNLOAD_CONTRACT_UNAVAILABLE");
    this.proofs.push(await executeFunctionDownload(page, target, contract, this.width, this.artifacts));
  }
}
