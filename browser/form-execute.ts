import { setTimeout } from "node:timers/promises";
import type { Locator, Page } from "playwright";
import { checkFormDocument, formBusinessFields } from "./form-document.js";
import { fillFormFields, formElement } from "./form-fill.js";
import type { FunctionFormContract, FunctionFormProof } from "./form-types.js";
import type { FunctionFormSession } from "./form-session.js";

export async function executeFunctionForm(
  page: Page,
  target: Locator,
  contract: FunctionFormContract,
  session: FunctionFormSession,
  origin: string,
): Promise<FunctionFormProof> {
  await checkFormDocument(target, contract, origin);
  await fillFormFields(target, contract.fields);
  const captcha = contract.fields.find((field) => field.name === "f_sicherheitscode" && !field.disabled);
  const submit = contract.fields.find((field) => field.type === "submit" && !field.disabled);
  if (!captcha || !submit) throw new Error("FUNCTION_FORM_CONTROL_UNSUPPORTED");
  let code = session.code(contract);
  for (let attempt = 0; !code && attempt < 50; attempt += 1) {
    await setTimeout(100);
    code = session.code(contract);
  }
  if (!code) throw new Error("FUNCTION_FORM_CHALLENGE_MISSING");
  const input = await formElement(target, captcha);
  const button = await formElement(target, submit);
  try {
    await input.fill(code);
    const valid = await target.evaluate((element) => element instanceof HTMLFormElement && element.checkValidity());
    if (!valid) throw new Error("FUNCTION_FORM_NATIVE_VALIDATION_FAILED");
    const expected = await formBusinessFields(target, contract);
    await setTimeout(2100);
    const result = await session.perform(contract, expected, () => button.click());
    await page.locator("[role=status]").filter({ hasText: contract.receipt_text }).waitFor({ state: "visible" });
    return { id: contract.id, case_id: contract.case_id, contract_sha256: contract.contract_sha256, ...result };
  } finally {
    await input.dispose();
    await button.dispose();
  }
}
