import type { Locator } from "playwright";
import type { FunctionFormContract, FunctionFormField } from "./form-types.js";

function ordered(value: unknown): string {
  if (Array.isArray(value)) return "[" + value.map(ordered).join(",") + "]";
  if (typeof value === "object" && value !== null) {
    const values = value as Record<string, unknown>;
    return (
      "{" +
      Object.keys(values)
        .sort()
        .map((key) => JSON.stringify(key) + ":" + ordered(values[key]))
        .join(",") +
      "}"
    );
  }
  return JSON.stringify(value) ?? "null";
}

export async function checkFormDocument(target: Locator, contract: FunctionFormContract, origin: string): Promise<void> {
  const actual = await target.evaluate((element) => {
    if (!(element instanceof HTMLFormElement)) throw new Error("FUNCTION_FORM_TARGET");
    return {
      action: element.action,
      method: element.method,
      enctype: element.enctype,
      fields: Array.from(element.elements).flatMap((element) => {
        if (
          !(
            element instanceof HTMLInputElement ||
            element instanceof HTMLTextAreaElement ||
            element instanceof HTMLSelectElement ||
            element instanceof HTMLButtonElement
          )
        )
          return [];
        const type = element instanceof HTMLTextAreaElement ? "textarea" : element instanceof HTMLSelectElement ? "select" : element.type;
        const field: Record<string, unknown> = {
          name: element.name,
          type,
          required: "required" in element && element.required,
          disabled: element.disabled,
        };
        if (element instanceof HTMLInputElement || element instanceof HTMLButtonElement)
          field.value = element.getAttribute("value") ?? (["checkbox", "radio"].includes(type) ? "on" : "");
        if (element instanceof HTMLTextAreaElement) field.value = element.defaultValue;
        if (element instanceof HTMLInputElement && ["checkbox", "radio"].includes(type)) field.checked = element.defaultChecked;
        for (const name of ["min", "max", "step", "pattern", "minlength", "maxlength", "accept", "size"]) {
          if (element.hasAttribute(name)) field[name] = element.getAttribute(name);
        }
        if (element instanceof HTMLSelectElement) {
          field.multiple = element.multiple;
          field.options = Array.from(element.options).map((option) => ({
            value: option.value,
            label: option.textContent?.replace(/\s+/gu, " ").trim() ?? "",
            selected: option.defaultSelected,
            disabled: option.disabled,
          }));
        }
        return [field];
      }),
    };
  });
  if (actual.action !== new URL(contract.path, origin).href || actual.method !== "post" || actual.enctype !== "application/x-www-form-urlencoded")
    throw new Error("FUNCTION_FORM_ACTION_CHANGED");
  const fields = actual.fields.filter((field) => field.name !== "website_url" || contract.fields.some((entry) => entry.name === "website_url"));
  const expected = contract.fields.map((field) => ordered(field.name === "f_sicherheitscode" ? { ...field, required: true } : field)).sort();
  const observed = fields.map((field) => ordered(field as unknown as FunctionFormField)).sort();
  if (JSON.stringify(observed) !== JSON.stringify(expected)) throw new Error("FUNCTION_FORM_FIELDS_CHANGED");
}

export async function formBusinessFields(target: Locator, contract: FunctionFormContract): Promise<Record<string, string>> {
  const fields = await target.evaluate((element) => {
    if (!(element instanceof HTMLFormElement)) throw new Error("FUNCTION_FORM_TARGET");
    return [...new FormData(element).entries()].map(([name, value]) => {
      if (typeof value !== "string") throw new Error("FUNCTION_FORM_FILE_UNSUPPORTED");
      return [name, value] as const;
    });
  });
  const ignored = new Set([
    "f_sicherheitscode",
    "website_url",
    ...contract.fields.filter((field) => ["button", "reset", "submit"].includes(field.type)).map((field) => field.name),
  ]);
  const selected = fields.filter(([name, value]) => !ignored.has(name) && value);
  if (new Set(selected.map(([name]) => name)).size !== selected.length) throw new Error("FUNCTION_FORM_FIELD_DUPLICATE");
  return Object.fromEntries(selected);
}
