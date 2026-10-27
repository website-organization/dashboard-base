export function element<T extends HTMLElement>(selector: string): T {
  const result = document.querySelector<T>(selector);
  if (!result) throw new Error(`Element fehlt: ${selector}`);
  return result;
}

export function showError(error: unknown): void {
  const notice = element("#notice");
  notice.textContent = error instanceof Error ? error.message : "Die Aktion ist fehlgeschlagen.";
  notice.setAttribute("role", "alert");
}

export function onAction(selector: string, callback: () => Promise<void>): void {
  const target = element(selector);
  target.addEventListener(target instanceof HTMLFormElement ? "submit" : "click", (event) => {
    event.preventDefault();
    const button = target instanceof HTMLButtonElement ? target : target.querySelector("button");
    if (button?.disabled) return;
    if (button) button.disabled = true;
    element("#notice").textContent = "";
    void callback()
      .catch(showError)
      .finally(() => {
        if (button) button.disabled = false;
      });
  });
}

export function cell(row: HTMLTableRowElement, value: string | number | boolean | null | undefined): HTMLTableCellElement {
  const result = row.insertCell();
  result.textContent = value === null || value === undefined ? "—" : String(value);
  return result;
}
