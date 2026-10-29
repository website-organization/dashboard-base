import type { WebsiteRecord } from "./generated/models/WebsiteRecord";

export function detail(target: HTMLElement, label: string, value: string): void {
  const line = document.createElement("div");
  const title = document.createElement("span");
  title.className = "website-label";
  title.textContent = label;
  const content = document.createElement("span");
  content.textContent = value;
  line.append(title, content);
  target.append(line);
}

export function websiteLink(target: HTMLElement, url: string | null, label: string, text: string | null): void {
  const line = document.createElement("div");
  const title = document.createElement("span");
  title.className = "website-label";
  title.textContent = label;
  const content = document.createElement(url ? "a" : "span");
  content.textContent = text ?? "—";
  if (content instanceof HTMLAnchorElement && url) {
    content.href = url;
    content.target = "_blank";
    content.rel = "noopener noreferrer";
  }
  line.append(title, content);
  target.append(line);
}

export function timestamp(value: string | null, fallback: string): string {
  return value ? new Date(value).toLocaleString("de-DE", { timeZoneName: "short" }) : fallback;
}

export function hostingDetails(target: HTMLElement, site: WebsiteRecord): void {
  detail(target, "Vorschau", site.preview_hosting_ipv4);
  detail(target, "Produktiv", site.hosting_ipv4 ? `${site.hosting_server_id ?? ""} · ${site.hosting_ipv4}` : "Noch nicht zugeordnet");
  const expires = timestamp(site.demo_expires_at, "Zeitpunkt fehlt");
  const lifecycle = {
    UNASSIGNED: "Keine Kundenzuordnung",
    NOT_PUBLISHED: "Noch nicht veröffentlicht",
    ACTIVE: `Bis ${expires}`,
    EXPIRED: `Abgelaufen am ${expires}`,
    PAID_PENDING_LIVE: "Bezahlt · bleibt bis zur Live-Prüfung erreichbar",
    RETIRED: timestamp(site.demo_retired_at, "Entfernt"),
  };
  detail(target, "Demo-Hostingfrist", lifecycle[site.demo_lifecycle_status]);
}
