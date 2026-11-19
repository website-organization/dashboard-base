import type { Request } from "playwright";
import type { FunctionFormContract } from "./form-types.js";
import { record } from "./function-values.js";

export function submittedFormFields(request: Request, contract: FunctionFormContract, expected: Record<string, string>): Record<string, string> {
  const body = request.postData();
  if (!body || Buffer.byteLength(body) > 32768) throw new Error("FUNCTION_FORM_SUBMISSION_SIZE");
  const type = request.headers()["content-type"]?.split(";", 1)[0];
  let entries: [string, string][];
  if (type === "application/x-www-form-urlencoded") entries = [...new URLSearchParams(body).entries()];
  else if (type === "application/json") {
    const value: unknown = JSON.parse(body);
    if (typeof value !== "object" || value === null || Array.isArray(value)) throw new Error("FUNCTION_FORM_SUBMISSION_FIELDS");
    entries = [];
    for (const [name, entry] of Object.entries(record(value))) {
      if (typeof entry !== "string") throw new Error("FUNCTION_FORM_SUBMISSION_FIELDS");
      entries.push([name, entry]);
    }
  } else throw new Error("FUNCTION_FORM_SUBMISSION_TYPE");
  if (new Set(entries.map(([name]) => name)).size !== entries.length) throw new Error("FUNCTION_FORM_SUBMISSION_DUPLICATE");
  const fields = Object.fromEntries(entries.filter(([name, value]) => !["f_sicherheitscode", "website_url"].includes(name) && value));
  const technical = new Set(contract.fields.filter((field) => ["submit", "button", "reset"].includes(field.type)).map((field) => field.name));
  const actual = Object.fromEntries(Object.entries(fields).filter(([name]) => !technical.has(name)));
  if (
    Object.keys(actual).sort().join() !== Object.keys(expected).sort().join() ||
    Object.entries(expected).some(([name, value]) => actual[name] !== value)
  )
    throw new Error("FUNCTION_FORM_SUBMISSION_CHANGED");
  return fields;
}
