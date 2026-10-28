import type { WebsiteInventoryApi } from "./generated/apis/WebsiteInventoryApi";
import type { WebsiteHealthApi } from "./generated/apis/WebsiteHealthApi";
import type { WebsiteRecord } from "./generated/models/WebsiteRecord";
import { element, onAction } from "../shared/elements";
import { modes, states, websiteRow } from "./website-row";
import { tablePageSize, tableState } from "./table-state";

export function websiteTable(client: WebsiteInventoryApi, health: WebsiteHealthApi, review: (slug: string) => Promise<void>): () => Promise<void> {
  const saved = tableState("websites", [
    "#website-search",
    "#website-mode",
    "#website-status",
    "#website-sort",
    "#website-direction",
    "#website-size",
  ]);
  let page = saved.page;
  let total = 0;
  let revision = 0;
  const value = (id: string): string => element<HTMLInputElement>(id).value;
  const sorts = ["live_published_at", "published_at", "slug", "name", "mode", "publication_status", "health_status", "health_checked_at"] as const;
  async function refresh(): Promise<void> {
    const requested = ++revision;
    const size = tablePageSize("#website-size");
    const response = await client.listWebsites({
      search: value("#website-search"),
      mode: Object.keys(modes).find((mode): mode is WebsiteRecord["mode"] => mode === value("#website-mode")),
      publicationStatus: Object.keys(states).find((state): state is WebsiteRecord["publication_status"] => state === value("#website-status")),
      sort: sorts.find((sort) => sort === value("#website-sort")) ?? "live_published_at",
      direction: value("#website-direction") === "asc" ? "asc" : "desc",
      page,
      pageSize: size,
    });
    if (requested !== revision) return;
    total = response.total;
    if (page > 1 && (page - 1) * size >= total) {
      page = Math.max(1, Math.ceil(total / size));
      await refresh();
      return;
    }
    const body = element<HTMLTableSectionElement>("#websites");
    body.replaceChildren();
    for (const site of response.items) {
      websiteRow(body.insertRow(), site, health, review, refresh);
    }
    element("#website-empty").hidden = total !== 0;
    element("#website-page").textContent = `Seite ${page} von ${Math.max(1, Math.ceil(total / size))} · ${total} Websites`;
    element<HTMLButtonElement>("#website-previous").disabled = page === 1;
    element<HTMLButtonElement>("#website-next").disabled = page * size >= total;
    saved.save(page);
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
    if (page * tablePageSize("#website-size") < total) page++;
    await refresh();
  });
  return refresh;
}
