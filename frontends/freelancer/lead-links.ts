import type { TargetRecord } from "./generated/models/TargetRecord";

export function contactLink(value: string, kind: "website" | "email" | "phone"): HTMLElement {
  const link = document.createElement("a");
  link.textContent = value || "—";
  if (kind === "website") {
    try {
      const url = new URL(value);
      if (!["http:", "https:"].includes(url.protocol)) throw new Error("Ungültiger Link");
      link.href = url.href;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
    } catch {
      const text = document.createElement("span");
      text.textContent = value || "—";
      return text;
    }
  } else if (value) link.href = kind === "phone" ? `tel:${value.replace(/\s/g, "")}` : `mailto:${encodeURIComponent(value)}`;
  return link;
}

export function leadContact(lead: TargetRecord): HTMLElement {
  const details = document.createElement("div");
  details.className = "lead-contact";
  const person = document.createElement("p");
  person.textContent = lead.contact_person || "Keine Kontaktperson angegeben";
  details.append(person, contactLink(lead.url, "website"), contactLink(lead.email, "email"), contactLink(lead.phone_number, "phone"));
  return details;
}
