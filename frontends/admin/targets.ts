import type { TargetsApi } from "./generated/apis/TargetsApi";
import { cell, element, onAction } from "../shared/elements";

export function targetTable(client: TargetsApi): () => Promise<void> {
  const sorts = [
    "id",
    "url",
    "contact_person",
    "email",
    "phone_number",
    "freelancer_id",
    "telephone_status",
    "email_approved",
    "invoice_status",
    "paid",
    "live",
  ] as const;
  const selector = element<HTMLSelectElement>("#sort");
  for (const value of sorts) selector.add(new Option(value, value));
  let page = 1;
  let total = 0;
  const select = (id: string): string => element<HTMLSelectElement>(id).value;
  const boolean = (id: string): boolean | undefined => (select(id) ? select(id) === "true" : undefined);
  async function refresh(): Promise<void> {
    const response = await client.listTargets({
      search: element<HTMLInputElement>("#search").value,
      freelancerId: select("#freelancer-filter") || undefined,
      telephoneStatus: select("#telephone-status") || undefined,
      invoiceStatus: select("#invoice") || undefined,
      emailApproved: boolean("#approved"),
      paid: boolean("#paid"),
      live: boolean("#live"),
      sort: sorts.find((value) => value === select("#sort")) ?? "id",
      direction: select("#direction") === "desc" ? "desc" : "asc",
      page,
      pageSize: 50,
    });
    total = response.total;
    const body = element<HTMLTableSectionElement>("#targets");
    body.replaceChildren();
    for (const target of response.items) {
      const row = body.insertRow();
      for (const value of [
        target.id,
        target.url,
        target.contact_person,
        target.email,
        target.phone_number,
        target.freelancer_id,
        target.telephone_status,
        target.email_approved ? "Ja" : "Nein",
        target.invoice_status,
        target.paid ? "Ja" : "Nein",
        target.live ? "Ja" : "Nein",
      ])
        cell(row, value);
    }
    element("#page").textContent = `Seite ${page} · ${total} Kontakte`;
    element<HTMLButtonElement>("#previous").disabled = page === 1;
    element<HTMLButtonElement>("#next").disabled = page * 50 >= total;
  }
  onAction("#filters", async () => {
    page = 1;
    await refresh();
  });
  onAction("#previous", async () => {
    if (page > 1) page--;
    await refresh();
  });
  onAction("#next", async () => {
    if (page * 50 < total) page++;
    await refresh();
  });
  return refresh;
}
