import type { WebsiteRecord } from "./generated/models/WebsiteRecord";

export function websiteHosting(row: HTMLTableRowElement, site: WebsiteRecord, view: "preview" | "live"): void {
  const target = row.insertCell();
  const assigned = site.hosting_server_id !== null && site.hosting_ipv4 !== null;
  target.textContent = view === "preview" ? "Dashboard" : assigned ? site.hosting_server_id : "Nicht zugeordnet";
  const address = view === "preview" ? site.preview_hosting_ipv4 : assigned ? site.hosting_ipv4 : null;
  if (address) {
    const value = document.createElement("div");
    value.textContent = address;
    target.append(value);
  }
}
