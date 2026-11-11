import type { AdminCustomersApi } from "./generated/apis/AdminCustomersApi";
import type { TargetsApi } from "./generated/apis/TargetsApi";
import type { MailApi } from "./generated/apis/MailApi";
import { element, onAction } from "../shared/elements";
import { customerRow } from "./customer-row";
import { tablePageSize } from "./table-state";

export function customerPreparations(
  client: AdminCustomersApi,
  targets: TargetsApi,
  mail: MailApi,
  website: (slug: string) => Promise<void>,
): (visible: boolean, search: string, size: ReturnType<typeof tablePageSize>) => Promise<void> {
  let page = 1;
  let total = 0;
  let search = "";
  let size: ReturnType<typeof tablePageSize> = 10;
  let revision = 0;
  let visible = false;
  async function refresh(): Promise<void> {
    const requested = ++revision;
    element("#customer-preparations").hidden = !visible;
    if (!visible) return;
    const records = await client.listAdminCustomers({ category: "DEMO_PREPARING", search, page, pageSize: size });
    if (requested !== revision) return;
    total = records.total;
    if (page > 1 && (page - 1) * size >= total) {
      page = Math.max(1, Math.ceil(total / size));
      await refresh();
      return;
    }
    const body = element<HTMLTableSectionElement>("#customer-preparing-rows");
    body.replaceChildren();
    for (const customer of records.items) customerRow(body.insertRow(), customer, targets, mail, website);
    element("#customer-preparations").hidden = total === 0;
    element("#customer-preparing-page").textContent = `Seite ${page} von ${Math.max(1, Math.ceil(total / size))} · ${total} in Vorbereitung`;
    element<HTMLButtonElement>("#customer-preparing-previous").disabled = page === 1;
    element<HTMLButtonElement>("#customer-preparing-next").disabled = page * size >= total;
  }
  onAction("#customer-preparing-previous", async () => {
    if (page > 1) page--;
    await refresh();
  });
  onAction("#customer-preparing-next", async () => {
    if (page * size < total) page++;
    await refresh();
  });
  return async (active, query, requestedSize) => {
    if (query !== search || requestedSize !== size) page = 1;
    visible = active;
    search = query;
    size = requestedSize;
    await refresh();
  };
}
