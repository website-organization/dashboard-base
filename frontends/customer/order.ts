import { configureLiveEvents } from "../shared/live-events";
import { liveView } from "../shared/live-view";

const main = document.querySelector<HTMLElement>("main[data-live-customer]");
if (!main?.dataset.liveCustomer) throw new Error("Kundenbereich nicht verfügbar.");
configureLiveEvents("/api/live?" + new URLSearchParams({ customer: main.dataset.liveCustomer }).toString());
document.addEventListener("input", (event) => {
  if (event.target instanceof HTMLInputElement && event.target.form) event.target.form.dataset.liveEdited = "true";
});
document.addEventListener("change", (event) => {
  if (event.target instanceof HTMLInputElement && event.target.form) event.target.form.dataset.liveEdited = "true";
});

function forms(section: HTMLElement, incoming: HTMLElement): boolean {
  let preserved = false;
  for (const form of section.querySelectorAll<HTMLFormElement>('form[data-live-edited="true"]')) {
    const updated = [...incoming.querySelectorAll<HTMLFormElement>("form")].find(
      (candidate) => candidate.getAttribute("action") === form.getAttribute("action"),
    );
    if (updated) {
      updated.replaceWith(form);
      preserved = true;
    }
  }
  return preserved;
}

async function refresh(): Promise<void> {
  if (!main) return;
  const response = await fetch(location.pathname, { credentials: "same-origin", cache: "no-store" });
  if (!response.ok) throw new Error("Der aktuelle Kundenstand konnte nicht geladen werden.");
  const html = new DOMParser().parseFromString(await response.text(), "text/html");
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
}

liveView({
  element: main,
  tables: [
    "customers",
    "customer_orders",
    "invoices",
    "payments",
    "domains",
    "portal_acceptances",
    "website_builds",
    "jobs",
    "publications",
    "offer_settings",
    "billing_settings",
  ],
  refresh,
});
