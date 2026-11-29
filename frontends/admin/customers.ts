import { unchanged } from "../shared/live-view";
import type { AdminCustomersApi } from "./generated/apis/AdminCustomersApi";
import type { TargetsApi } from "./generated/apis/TargetsApi";
import type { MailApi } from "./generated/apis/MailApi";
import type { AdminCustomer } from "./generated/models/AdminCustomer";
import { element, onAction, showError } from "../shared/elements";
import { customerRow } from "./customer-row";
import { customerCategories, customerColumns } from "./customer-stages";
import { customerPanels } from "./customer-layout";
import { sectionNavigation } from "./section-navigation";
import { tablePageSize, tableState } from "./table-state";

export function customerTable(
  client: AdminCustomersApi,
  targets: TargetsApi,
  mail: MailApi,
  website: (slug: string) => Promise<void>,
): () => Promise<void> {
  const saved = tableState("customers", ["#customer-search", "#customer-size"]);
  let page = saved.page;
  let category: AdminCustomer["category"] = "DEMO_REVIEW";
  let total = 0;
  let revision = 0;
  let initializing = true;
  async function refresh(): Promise<void> {
    const requested = ++revision;
    const size = tablePageSize("#customer-size");
    const response = await client.listAdminCustomers({ search: element<HTMLInputElement>("#customer-search").value, category, page, pageSize: size });
    if (requested !== revision) return;
    total = response.total;
    if (page > 1 && (page - 1) * size >= total) {
      page = Math.max(1, Math.ceil(total / size));
      await refresh();
      return;
    }
    for (const panel of customerPanels) {
      const counter = document.createElement("span");
      counter.className = "tab-count";
      counter.textContent = String(response.counts[panel.id] ?? 0);
      element(`#customers-tab-${panel.id}`).replaceChildren(document.createTextNode(panel.label + " "), counter);
    }
    if (unchanged(element("#customers"), [category, page, size, response])) return;
    const columns = element("#customer-columns");
    columns.replaceChildren();
    for (const title of customerColumns(category)) {
      const heading = document.createElement("th");
      heading.scope = "col";
      heading.textContent = title;
      columns.append(heading);
    }
    const body = element<HTMLTableSectionElement>("#customers");
    body.replaceChildren();
    for (const customer of response.items) {
      const row = body.insertRow();
      row.id = `admin-customer-${customer.customer_id}`;
      customerRow(row, customer, targets, mail, website, client, refresh);
    }
    element("#customer-empty").hidden = total !== 0;
    element("#customer-empty").textContent =
      category === "DEMO_REVIEW" ? "Keine Demo ist aktuell bereit zur Admin-Abnahme." : "Keine passenden Kunden.";
    element("#customer-page").textContent = `Seite ${page} von ${Math.max(1, Math.ceil(total / size))} · ${total} Kunden`;
    element<HTMLButtonElement>("#customer-previous").disabled = page === 1;
    element<HTMLButtonElement>("#customer-next").disabled = page * size >= total;
    saved.save(page);
  }
  sectionNavigation("customers", customerPanels, (id) => {
    const selected = Object.keys(customerCategories).find((key): key is AdminCustomer["category"] => key === id);
    if (!selected) return;
    category = selected;
    element(`#customers-panel-${id}`).append(element("#customer-list"));
    if (!initializing) {
      page = 1;
      void refresh().catch(showError);
    }
  });
  initializing = false;
  onAction("#refresh-customers", refresh);
  onAction("#customer-filters", async () => {
    page = 1;
    await refresh();
  });
  onAction("#customer-previous", async () => {
    if (page > 1) page--;
    await refresh();
  });
  onAction("#customer-next", async () => {
    if (page * tablePageSize("#customer-size") < total) page++;
    await refresh();
  });
  return refresh;
}
