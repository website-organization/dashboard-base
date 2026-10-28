import { element } from "../shared/elements";

let scope = "";

export function configureTableState(identifier: number): void {
  scope = `admin:${identifier}:`;
}

export function savedState(name: string): Record<string, unknown> {
  try {
    const value: unknown = JSON.parse(sessionStorage.getItem(scope + name) ?? "{}");
    return typeof value === "object" && value !== null && !Array.isArray(value) ? (value as Record<string, unknown>) : {};
  } catch {
    return {};
  }
}

export function saveState(name: string, value: Record<string, unknown>): void {
  try {
    sessionStorage.setItem(scope + name, JSON.stringify(value));
  } catch {
    return;
  }
}

export function tableState(name: string, fields: string[]): { page: number; save: (page: number) => void } {
  const saved = savedState(name);
  for (const selector of fields) {
    const value = saved[selector];
    if (typeof value === "string" && value.length <= 200) {
      const control = element<HTMLInputElement | HTMLSelectElement>(selector);
      if (control instanceof HTMLSelectElement && !Array.from(control.options).some((option) => option.value === value)) {
        control.dataset.restoredValue = value;
      } else control.value = value;
    }
  }
  const page = typeof saved.page === "number" && Number.isInteger(saved.page) && saved.page > 0 && saved.page <= 2147483647 ? saved.page : 1;
  return {
    page,
    save: (current) => {
      const values = Object.fromEntries(fields.map((selector) => [selector, element<HTMLInputElement | HTMLSelectElement>(selector).value]));
      saveState(name, { ...values, page: current });
    },
  };
}

export function tablePageSize(selector: string): 10 | 20 | 50 {
  const value = Number(element<HTMLSelectElement>(selector).value);
  if (value !== 10 && value !== 20 && value !== 50) throw new Error("Bitte 10, 20 oder 50 Zeilen wählen.");
  return value;
}
