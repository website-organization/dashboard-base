import type { FunctionCase } from "./function-types.js";
import type { FunctionFormContract, FunctionFormField } from "./form-types.js";
import { digest, record, string } from "./function-values.js";

export function formField(value: unknown): FunctionFormField {
  const field = record(value);
  const constraints = ["min", "max", "step", "pattern", "minlength", "maxlength", "accept", "size"];
  const keys = ["name", "type", "required", "disabled", "value", "checked", "multiple", "options", ...constraints];
  if (Object.keys(field).some((key) => !keys.includes(key))) throw new Error("FUNCTION_FORM_FIELD_PROPERTIES");
  if (!string(field.name, 150, true) || [...field.name].some((character) => character.charCodeAt(0) < 32 || character.charCodeAt(0) === 127))
    throw new Error("FUNCTION_FORM_FIELD_NAME");
  if (!string(field.type, 30) || typeof field.required !== "boolean" || typeof field.disabled !== "boolean")
    throw new Error("FUNCTION_FORM_FIELD_TYPE");
  for (const key of ["value", ...constraints]) {
    if (key in field && !string(field[key], 8000, true)) throw new Error("FUNCTION_FORM_FIELD_VALUE");
  }
  for (const key of ["checked", "multiple"]) {
    if (key in field && typeof field[key] !== "boolean") throw new Error("FUNCTION_FORM_FIELD_BOOLEAN");
  }
  if ("options" in field) {
    if (!Array.isArray(field.options) || field.options.length > 256) throw new Error("FUNCTION_FORM_OPTIONS");
    for (const value of field.options) {
      const option = record(value);
      if (
        Object.keys(option).sort().join() !== "disabled,label,selected,value" ||
        !string(option.value, 8000, true) ||
        !string(option.label, 8000, true) ||
        typeof option.selected !== "boolean" ||
        typeof option.disabled !== "boolean"
      )
        throw new Error("FUNCTION_FORM_OPTION");
    }
  }
  return field as unknown as FunctionFormField;
}

export function formContract(value: unknown): FunctionFormContract {
  const contract = record(value);
  const keys = "backend_version,build_id,case_id,contract_sha256,fields,id,key,language,path,receipt_text,source_sha256";
  if (Object.keys(contract).sort().join() !== keys) throw new Error("FUNCTION_FORM_CONTRACT_FIELDS");
  if (!string(contract.id, 100) || !/^p[0-9]{1,3}:form[0-9]{1,3}$/.test(contract.id)) throw new Error("FUNCTION_FORM_ID");
  if (!string(contract.case_id, 64) || !/^[a-z0-9][a-z0-9_-]{0,63}$/.test(contract.case_id)) throw new Error("FUNCTION_FORM_CASE");
  for (const key of ["build_id", "backend_version"]) {
    const value = contract[key];
    if (typeof value !== "number" || !Number.isSafeInteger(value) || value < 1 || value > 2147483647) throw new Error("FUNCTION_FORM_VERSION");
  }
  if (!digest(contract.key) || !digest(contract.source_sha256) || !digest(contract.contract_sha256)) throw new Error("FUNCTION_FORM_IDENTITY");
  if (contract.path !== `/__forms/${String(contract.build_id)}/${contract.key}`) throw new Error("FUNCTION_FORM_PATH");
  if (typeof contract.language !== "string" || !["de", "en", "es", "fr", "ru"].includes(contract.language)) throw new Error("FUNCTION_FORM_LANGUAGE");
  if (!string(contract.receipt_text, 1000)) throw new Error("FUNCTION_FORM_RECEIPT_TEXT");
  if (!Array.isArray(contract.fields) || contract.fields.length < 1 || contract.fields.length > 128) throw new Error("FUNCTION_FORM_FIELDS");
  contract.fields.map(formField);
  return contract as unknown as FunctionFormContract;
}

export function functionForms(value: unknown, cases: FunctionCase[]): FunctionFormContract[] {
  const required = cases.flatMap((scenario) =>
    scenario.steps.filter((step) => step.kind === "form").map((step) => ({ id: step.value, case_id: scenario.id })),
  );
  if (!Array.isArray(value) || value.length < 1 || value.length > 16 || value.length !== required.length) throw new Error("FUNCTION_FORM_PLAN_SCOPE");
  const contracts = value.map(formContract);
  if (
    new Set(contracts.map((contract) => contract.id)).size !== contracts.length ||
    contracts.some((contract) => !required.some((entry) => entry.id === contract.id && entry.case_id === contract.case_id))
  )
    throw new Error("FUNCTION_FORM_PLAN_BINDING");
  return contracts;
}
