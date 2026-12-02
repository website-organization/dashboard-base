import type { Locator, Page } from "playwright";
import type { FunctionCase } from "./function-types.js";
import type { FunctionFormContract, FunctionFormProof } from "./form-types.js";
import { formContract } from "./form-protocol.js";
import { FunctionFormSession } from "./form-session.js";
import { executeFunctionForm } from "./form-execute.js";

export function iterationForms(value: unknown, cases: FunctionCase[]): FunctionFormContract[] {
  const required = cases.flatMap((scenario) =>
    scenario.steps.filter((step) => step.kind === "form").map((step) => ({ id: step.value, case_id: scenario.id })),
  );
  const entries = value ?? [];
  if (!Array.isArray(entries) || entries.length !== required.length) throw new Error("INSPECTION_FORMS_MISSING");
  const contracts = (entries as unknown[]).map(formContract);
  if (
    new Set(contracts.map((entry) => entry.id)).size !== contracts.length ||
    contracts.some((entry) => !required.some((own) => own.id === entry.id && own.case_id === entry.case_id))
  )
    throw new Error("INSPECTION_FORMS_SCOPE");
  return contracts;
}

export class IterationForms {
  readonly proofs: FunctionFormProof[] = [];
  readonly session: FunctionFormSession;

  constructor(private readonly contracts: FunctionFormContract[]) {
    this.session = new FunctionFormSession(contracts);
  }

  async perform(page: Page, target: Locator, identifier: string, caseId: string, origin: string): Promise<void> {
    const contract = this.contracts.find((entry) => entry.id === identifier && entry.case_id === caseId);
    if (!contract || this.proofs.some((entry) => entry.id === identifier)) throw new Error("FUNCTION_FORM_CONTRACT_UNAVAILABLE");
    this.proofs.push(await executeFunctionForm(page, target, contract, this.session, origin));
  }
}
