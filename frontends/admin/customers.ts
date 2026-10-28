import type { AdminCustomersApi } from "./generated/apis/AdminCustomersApi";
import { element, onAction } from "../shared/elements";
import { customerCategories, customerRow } from "./customer-row";
import { tablePageSize, tableState } from "./table-state";

export function customerTable(client: AdminCustomersApi, changed: () => Promise<void>): () => Promise<void> {
  const saved = tableState("customers", ["#customer-search", "#customer-category", "#customer-size"]);
  let page = saved.page;
  let total = 0;
  let revision = 0;
  async function refresh(): Promise<void> {
    const requested = ++revision;
    const size = tablePageSize("#customer-size");
    const category = element<HTMLSelectElement>("#customer-category").value;
    const response = await client.listAdminCustomers({
      search: element<HTMLInputElement>("#customer-search").value,
      category: Object.keys(customerCategories).find((value): value is keyof typeof customerCategories => value === category),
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
    const body = element<HTMLTableSectionElement>("#customers");
    body.replaceChildren();
    const approved = async (): Promise<void> => {
      await Promise.all([refresh(), changed()]);
      element("#notice").textContent = "Kunde für den geprüften Website-Stand freigegeben.";
    };
    for (const customer of response.items) customerRow(body.insertRow(), customer, client, approved);
    element("#customer-empty").hidden = total !== 0;
    element("#customer-page").textContent = `Seite ${page} von ${Math.max(1, Math.ceil(total / size))} · ${total} Kunden`;
    element<HTMLButtonElement>("#customer-previous").disabled = page === 1;
    element<HTMLButtonElement>("#customer-next").disabled = page * size >= total;
    saved.save(page);
  }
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
