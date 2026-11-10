import type { WebsiteInventoryApi } from "./generated/apis/WebsiteInventoryApi";
import type { TargetsApi } from "./generated/apis/TargetsApi";
import type { AdminCustomersApi } from "./generated/apis/AdminCustomersApi";
import { element, onAction, showError } from "../shared/elements";
import { websiteRow } from "./website-row";
import { websitePanels } from "./website-layout";
import { sectionNavigation } from "./section-navigation";
import { tablePageSize, tableState } from "./table-state";

export function websiteTable(
  client: WebsiteInventoryApi,
  targets: TargetsApi,
  customers: AdminCustomersApi,
  details: (slug: string) => Promise<void>,
): () => Promise<void> {
  const saved = tableState("websites", ["#website-search", "#website-sort", "#website-direction", "#website-size"]);
  let page = saved.page;
  let total = 0;
  let revision = 0;
  let view: "preview" | "live" = "preview";
  let initializing = true;
  const value = (id: string): string => element<HTMLInputElement>(id).value;
  const sorts = ["published_at", "slug", "name", "health_status", "health_checked_at"] as const;
  async function refresh(): Promise<void> {
    const requested = ++revision;
    const size = tablePageSize("#website-size");
    const response = await client.listWebsites({
      search: value("#website-search"),
      view,
      sort: sorts.find((sort) => sort === value("#website-sort")) ?? "name",
      direction: value("#website-direction") === "desc" ? "desc" : "asc",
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
    for (const site of response.items) websiteRow(body.insertRow(), site, view, targets, customers, details);
    element("#website-empty").hidden = total !== 0;
    element("#website-page").textContent = `Seite ${page} von ${Math.max(1, Math.ceil(total / size))} · ${total} Websites`;
    element<HTMLButtonElement>("#website-previous").disabled = page === 1;
    element<HTMLButtonElement>("#website-next").disabled = page * size >= total;
    saved.save(page);
  }
  sectionNavigation("websites", websitePanels, (id) => {
    if (id !== "preview" && id !== "live") return;
    view = id;
    element(`#websites-panel-${id}`).append(element("#website-list"));
    const label = id === "preview" ? "Vorschauwebsites" : "Livewebsites";
    element("#website-section-title").textContent = label;
    element("#website-caption").textContent = label;
    if (!initializing) {
      page = 1;
      void refresh().catch(showError);
    }
  });
  initializing = false;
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
  const timer = setInterval(() => {
    if (!document.hidden && !element("#panel-websites").hidden) void refresh().catch(showError);
  }, 15000);
  window.addEventListener("pagehide", () => clearInterval(timer), { once: true });
  return refresh;
}
