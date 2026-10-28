import type { WebsiteInventoryApi } from "./generated/apis/WebsiteInventoryApi";
import type { WebsiteHealthApi } from "./generated/apis/WebsiteHealthApi";
import type { WebsiteRecord } from "./generated/models/WebsiteRecord";
import { cell, element, onAction } from "../shared/elements";
import { describeHealth } from "./website-health";

const modes: Record<WebsiteRecord["mode"], string> = { DEMO: "Demo", PREVIEW: "Preview", LIVE: "Live", UNPUBLISHED: "Nicht veröffentlicht" };
const states: Record<WebsiteRecord["publication_status"], string> = {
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

export function websiteTable(client: WebsiteInventoryApi, health: WebsiteHealthApi, review: (slug: string) => Promise<void>): () => Promise<void> {
  let page = 1;
  let total = 0;
  let revision = 0;
  const value = (id: string): string => element<HTMLInputElement>(id).value;
  const sorts = ["published_at", "slug", "name", "mode", "publication_status", "health_status", "health_checked_at"] as const;
  async function refresh(): Promise<void> {
    const requested = ++revision;
    const response = await client.listWebsites({
      search: value("#website-search"),
      mode: Object.keys(modes).find((mode): mode is WebsiteRecord["mode"] => mode === value("#website-mode")),
      publicationStatus: Object.keys(states).find((state): state is WebsiteRecord["publication_status"] => state === value("#website-status")),
      sort: sorts.find((sort) => sort === value("#website-sort")) ?? "published_at",
      direction: value("#website-direction") === "asc" ? "asc" : "desc",
      page,
      pageSize: 25,
    });
    if (requested !== revision) return;
    total = response.total;
    if (page > 1 && (page - 1) * 25 >= total) {
      page = Math.max(1, Math.ceil(total / 25));
      await refresh();
      return;
    }
    const body = element<HTMLTableSectionElement>("#websites");
    body.replaceChildren();
    for (const site of response.items) {
      const row = body.insertRow();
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
      const published = site.published_at
        ? new Date(site.published_at).toLocaleString("de-DE", { timeZoneName: "short" })
        : "Noch nicht veröffentlicht";
      cell(row, `${site.commit?.slice(0, 8) ?? "—"} · ${published}`);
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
    element("#website-empty").hidden = total !== 0;
    element("#website-page").textContent = `Seite ${page} · ${total} Websites`;
    element<HTMLButtonElement>("#website-previous").disabled = page === 1;
    element<HTMLButtonElement>("#website-next").disabled = page * 25 >= total;
  }
  onAction("#refresh-websites", refresh);
  onAction("#website-filters", async () => {
    page = 1;
    await refresh();
  });
  onAction("#website-previous", async () => {
    if (page > 1) page--;
    await refresh();
  });
  onAction("#website-next", async () => {
    if (page * 25 < total) page++;
    await refresh();
  });
  return refresh;
}
