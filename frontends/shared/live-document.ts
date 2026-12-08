import { retainLiveFocus } from "./live-focus";

function forms(section: HTMLElement, incoming: HTMLElement): boolean {
  let preserved = false;
  for (const form of section.querySelectorAll<HTMLFormElement>('form[data-live-edited="true"]')) {
    const updated = [...incoming.querySelectorAll<HTMLFormElement>("form")].find(
      (candidate) => candidate.getAttribute("action") === form.getAttribute("action"),
    );
    if (updated) {
      const previousControls = [...form.elements];
      for (const [index, control] of [...updated.elements].entries()) {
        const previous = previousControls[index];
        if (
          (control instanceof HTMLInputElement || control instanceof HTMLTextAreaElement || control instanceof HTMLButtonElement) &&
          (previous instanceof HTMLInputElement || previous instanceof HTMLTextAreaElement || previous instanceof HTMLButtonElement) &&
          control.tagName === previous.tagName &&
          control.getAttribute("name") === previous.getAttribute("name")
        ) {
          previous.disabled = control.disabled;
          if (
            form.hasAttribute("data-review-changes") &&
            previous instanceof HTMLInputElement &&
            control instanceof HTMLInputElement &&
            previous.type === "hidden" &&
            ["build_id", "csrf_token"].includes(previous.name)
          )
            previous.value = control.value;
        }
      }
      updated.replaceWith(form);
      preserved = true;
    }
  }
  return preserved;
}

export async function refreshLiveDocument(main: HTMLElement): Promise<void> {
  const response = await fetch(location.pathname, { credentials: "same-origin", cache: "no-store" });
  if (!response.ok) throw new Error("Der aktuelle Kundenstand konnte nicht geladen werden.");
  const html = new DOMParser().parseFromString(await response.text(), "text/html");
  const restoreFocus = retainLiveFocus(main);
  const heading = main.querySelector(":scope > header");
  const newHeading = html.querySelector("main > header");
  if (heading && newHeading && heading.outerHTML !== newHeading.outerHTML) heading.replaceWith(newHeading);
  const incoming = [...html.querySelectorAll<HTMLElement>("main > section[aria-labelledby]")];
  const existing = [...main.querySelectorAll<HTMLElement>(":scope > section[aria-labelledby]")];
  const key = (section: HTMLElement): string => section.getAttribute("aria-labelledby") ?? "";
  if (!incoming.length) throw new Error("Der Kundenstand ist unvollständig.");
  let preserved = false;
  for (const section of existing) {
    if (!incoming.some((candidate) => key(candidate) === key(section))) section.remove();
  }
  for (const [index, section] of incoming.entries()) {
    const previous = existing.find((candidate) => key(candidate) === key(section));
    if (previous) {
      if (previous.outerHTML === section.outerHTML) continue;
      const expanded = [...previous.querySelectorAll("details")];
      for (const [index, detail] of [...section.querySelectorAll("details")].entries()) {
        const saved = expanded[index];
        if (saved?.querySelector("summary")?.textContent === detail.querySelector("summary")?.textContent) detail.open = saved.open;
      }
      preserved = forms(previous, section) || preserved;
      previous.replaceWith(section);
    } else {
      const next = incoming
        .slice(index + 1)
        .map((candidate) => main.querySelector(`section[aria-labelledby="${CSS.escape(key(candidate))}"]`))
        .find((candidate) => candidate !== null);
      main.insertBefore(section, next ?? null);
    }
  }
  let notice = main.querySelector<HTMLElement>("#order-live-status");
  if (!notice) {
    notice = document.createElement("p");
    notice.id = "order-live-status";
    notice.setAttribute("role", "status");
    main.append(notice);
  }
  notice.textContent = preserved
    ? "Der aktuelle Stand wurde aktualisiert. Ihre ungespeicherten Eingaben bleiben erhalten; prüfen Sie die Angaben vor dem Absenden."
    : "";
  restoreFocus();
}
