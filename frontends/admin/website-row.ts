import type { WebsiteRecord } from "./generated/models/WebsiteRecord";
import type { WebsiteHealthApi } from "./generated/apis/WebsiteHealthApi";
import { cell, element, onAction } from "../shared/elements";
import { describeHealth } from "./website-health";

export const modes: Record<WebsiteRecord["mode"], string> = { DEMO: "Demo", PREVIEW: "Preview", LIVE: "Live", UNPUBLISHED: "Nicht veröffentlicht" };
export const states: Record<WebsiteRecord["publication_status"], string> = {
  PUBLISHED: "Veröffentlicht",
  READY: "Freigegeben",
  REVIEW_PENDING: "Prüfung offen",
  PUBLICATION_PENDING: "Veröffentlichung ausstehend",
  BUILD_PENDING: "Erstellung läuft",
  FAILED: "Fehlgeschlagen",
  NOT_PUBLISHED: "Nicht veröffentlicht",
  LIVE: "Live",
  EXPIRED: "Demo abgelaufen",
  RETIRED: "Demo entfernt",
};

function linkCell(row: HTMLTableRowElement, url: string | null, label: string | null): void {
  const target = row.insertCell();
  if (!url) {
    target.textContent = label ?? "—";
    return;
  }
  const link = document.createElement("a");
  link.href = url;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  link.textContent = label ?? url;
  target.append(link);
}

export function websiteRow(
  row: HTMLTableRowElement,
  site: WebsiteRecord,
  health: WebsiteHealthApi,
  review: (slug: string) => Promise<void>,
  refresh: () => Promise<void>,
): void {
  cell(row, site.name === site.slug ? site.slug : `${site.name} (${site.slug})`);
  cell(row, `${modes[site.mode]} · ${states[site.publication_status]}${site.error ? ` · ${site.error}` : ""}`);
  linkCell(row, site.preview_url, site.preview_url);
  linkCell(row, site.production_url, site.domain);
  linkCell(row, site.customer_url, site.customer_id);
  if (site.customer_id) {
    const copy = document.createElement("button");
    copy.type = "button";
    copy.className = "secondary";
    copy.textContent = "ID kopieren";
    copy.id = `website-code-${site.slug}`;
    row.cells[4].append(copy);
    onAction(`#${copy.id}`, async () => {
      if (site.customer_id) await navigator.clipboard.writeText(site.customer_id);
      element("#notice").textContent = "Kunden-ID kopiert.";
    });
  }
  const expires = site.demo_expires_at ? new Date(site.demo_expires_at).toLocaleString("de-DE", { timeZoneName: "short" }) : "—";
  const lifecycle = {
    UNASSIGNED: "Keine Kundenzuordnung",
    NOT_PUBLISHED: "Noch nicht veröffentlicht",
    ACTIVE: `Bis ${expires}`,
    EXPIRED: `Abgelaufen am ${expires}`,
    PAID_PENDING_LIVE: "Bezahlt · bleibt bis zur Live-Prüfung erreichbar",
    RETIRED: site.demo_retired_at ? `Entfernt am ${new Date(site.demo_retired_at).toLocaleString("de-DE")}` : "Entfernt",
  };
  cell(row, lifecycle[site.demo_lifecycle_status]);
  const assigned = site.hosting_ipv4 ? `${site.hosting_server_id ?? ""} · ${site.hosting_ipv4}` : "noch nicht zugeordnet";
  cell(row, `Vorschau: ${site.preview_hosting_ipv4} · Produktiv: ${assigned}`);
  const published = site.published_at ? new Date(site.published_at).toLocaleString("de-DE", { timeZoneName: "short" }) : "Noch nicht veröffentlicht";
  cell(row, `${site.commit?.slice(0, 8) ?? "—"} · ${published}`);
  const live = site.live_published_at
    ? new Date(site.live_published_at).toLocaleString("de-DE", { timeZoneName: "short" })
    : site.mode === "LIVE"
      ? "Zeitpunkt nicht dokumentiert"
      : "Noch nicht live";
  cell(row, live);
  cell(row, `${(site.last_health_mode ?? site.health_mode) === "production" ? "Live" : "Vorschau"}: ${describeHealth(site.health)}`);
  const actions = row.insertCell();
  if (site.preview_url) {
    const inspect = document.createElement("button");
    inspect.type = "button";
    inspect.className = "secondary";
    inspect.textContent = "Intern prüfen";
    inspect.id = `website-review-${site.slug}`;
    actions.append(inspect);
    onAction(`#${inspect.id}`, async () => {
      await review(site.slug);
    });
    const check = document.createElement("button");
    check.type = "button";
    check.textContent = "Healthcheck";
    check.id = `website-health-${site.slug}`;
    actions.append(check);
    onAction(`#${check.id}`, async () => {
      await health.checkWebsiteHealth({ slug: site.slug, mode: site.health_mode });
      await refresh();
    });
  }
}
