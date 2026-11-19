import type { ElementHandle, Locator } from "playwright";
import type { FunctionFormField } from "./form-types.js";

export async function formElement(target: Locator, field: FunctionFormField): Promise<ElementHandle<Element>> {
  const handle = await target.evaluateHandle((element, field) => {
    if (!(element instanceof HTMLFormElement)) throw new Error("FUNCTION_FORM_TARGET");
    return (
      Array.from(element.elements).find((entry) => {
        if (
          !(
            entry instanceof HTMLInputElement ||
            entry instanceof HTMLTextAreaElement ||
            entry instanceof HTMLSelectElement ||
            entry instanceof HTMLButtonElement
          )
        )
          return false;
        if (entry.name !== field.name) return false;
        return !["checkbox", "radio"].includes(field.type) || (entry instanceof HTMLInputElement && entry.value === field.value);
      }) ?? null
    );
  }, field);
  const element = handle.asElement();
  if (!element) {
    await handle.dispose();
    throw new Error("FUNCTION_FORM_FIELD_MISSING");
  }
  return element;
}

export function formSample(field: FunctionFormField): string {
  if (field.value) return field.value;
  if (field.type === "email" || /email|e-mail/iu.test(field.name)) return "own-visitor@example.invalid";
  if (/telefon|phone|fax/iu.test(field.name)) return "03012345678";
  if (field.type === "number") {
    const minimum = field.min ? Number(field.min) : 1;
    if (!Number.isFinite(minimum)) throw new Error("FUNCTION_FORM_NUMBER_UNSUPPORTED");
    return String(minimum);
  }
  if (field.type === "date") return "2026-01-01";
  let sample = "Eigene Website-Prüfung";
  const minimum = Number(field.minlength ?? 0);
  const maximum = Number(field.maxlength ?? 2000);
  if (!Number.isInteger(minimum) || !Number.isInteger(maximum) || minimum < 0 || maximum < 1 || minimum > maximum || minimum > 2000)
    throw new Error("FUNCTION_FORM_LENGTH_UNSUPPORTED");
  sample = sample.padEnd(minimum, "x").slice(0, Math.min(maximum, 2000));
  return sample;
}

export async function fillFormFields(target: Locator, fields: FunctionFormField[]): Promise<void> {
  const radios = new Set<string>();
  for (const field of fields) {
    if (!field.name || field.disabled || ["submit", "reset", "button"].includes(field.type) || field.name === "f_sicherheitscode") continue;
    if (field.type === "radio" && radios.has(field.name)) continue;
    const element = await formElement(target, field);
    try {
      if (["checkbox", "radio"].includes(field.type)) {
        await element.check();
        radios.add(field.name);
      } else if (field.type === "select") {
        const option = field.options?.find((option) => !option.disabled && option.value);
        if (!option) throw new Error("FUNCTION_FORM_OPTION_UNSUPPORTED");
        await element.selectOption(option.value);
      } else if (["text", "textarea", "email", "tel", "search", "url", "number", "date"].includes(field.type)) {
        await element.fill(formSample(field));
      } else throw new Error("FUNCTION_FORM_FIELD_UNSUPPORTED");
    } finally {
      await element.dispose();
    }
  }
}
