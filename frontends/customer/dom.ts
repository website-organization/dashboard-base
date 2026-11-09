export function node<T extends HTMLElement>(selector: string, root: ParentNode = document): T {
  const result = root.querySelector<T>(selector);
  if (!result) throw new Error(`Element fehlt: ${selector}`);
  return result;
}

export function requestKey(): string {
  return crypto.randomUUID().replaceAll("-", "");
}

export function setText(element: HTMLElement, value: string): void {
  if (element.textContent !== value) element.textContent = value;
}

export function germanDate(value: string): string {
  return new Intl.DateTimeFormat("de-DE", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "Europe/Berlin",
  }).format(new Date(value));
}
