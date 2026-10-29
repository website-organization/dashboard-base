import type { WebsiteRecord } from "./generated/models/WebsiteRecord";
import type { WebsiteHealthApi } from "./generated/apis/WebsiteHealthApi";
import { onAction } from "../shared/elements";
import { hostingDetails, detail, timestamp, websiteLink } from "./website-details";
import { websiteCopy } from "./website-copy";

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

export function websiteRow(
  row: HTMLTableRowElement,
  site: WebsiteRecord,
  health: WebsiteHealthApi,
  review: (slug: string) => Promise<void>,
  refresh: () => Promise<void>,
): void {
  const identity = row.insertCell();
  const name = document.createElement("strong");
  name.textContent = site.name;
  identity.append(name);
  if (site.name !== site.slug) detail(identity, "Slug", site.slug);
  detail(identity, modes[site.mode], states[site.publication_status]);
  if (site.error) detail(identity, "Fehler", site.error);
  const addresses = row.insertCell();
  websiteLink(addresses, site.preview_url, "Vorschau", site.preview_url);
  websiteLink(addresses, site.production_url, "Produktiv", site.domain);
  const customer = row.insertCell();
  websiteLink(customer, site.customer_url, "Kunden-ID", site.customer_id);
  if (site.customer_id) websiteCopy(customer, site.slug, site.customer_id);
  hostingDetails(row.insertCell(), site);
  const publication = row.insertCell();
  detail(publication, "Letzte Veröffentlichung", timestamp(site.published_at, "Noch nicht veröffentlicht"));
  detail(publication, "Commit", site.commit?.slice(0, 8) ?? "—");
  detail(
    publication,
    "Erfolgreiche Liveschaltung",
    timestamp(site.live_published_at, site.mode === "LIVE" ? "Nicht dokumentiert" : "Noch nicht live"),
  );
  const result = row.insertCell();
  const statuses = { NEVER: "Noch nie geprüft", PASSED: "Erfolgreich", FAILED: "Fehlgeschlagen" };
  const status = document.createElement("strong");
  status.className = site.health.stale ? "health-stale" : `health-${site.health.status.toLowerCase()}`;
  status.textContent = statuses[site.health.status];
  result.append(status);
  detail(result, "Prüfziel", (site.last_health_mode ?? site.health_mode) === "production" ? "Live" : "Vorschau");
  if (site.health.checked_at) detail(result, "Geprüft am", timestamp(site.health.checked_at, "Zeitpunkt fehlt"));
  if (site.health.stale) detail(result, "Veraltet", "Website-Stand oder Prüfziel geändert");
  if (site.health.failures.length) detail(result, "Fehler", site.health.failures.join(" "));
  const actions = row.insertCell();
  actions.className = "website-actions";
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
