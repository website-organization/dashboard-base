import type { TargetsApi } from "./generated/apis/TargetsApi";
import { cell, element, onAction } from "../shared/elements";

type TargetSort = NonNullable<NonNullable<Parameters<TargetsApi["listTargets"]>[0]>["sort"]>;

export function targetTable(client: TargetsApi): () => Promise<void> {
  const sorts: Record<TargetSort, string> = {
    id: "Target-ID",
    url: "Website",
    contact_person: "Kontaktperson",
    email: "E-Mail",
    phone_number: "Telefon",
    freelancer_id: "Bearbeiter-ID",
    freelancer_username: "Bearbeitername",
    telephone_status: "Anrufstatus",
    email_approved: "E-Mail-Freigabe",
    invoice_status: "Rechnungsstatus",
    paid: "Bezahlt",
    live: "Live",
  };
  const selector = element<HTMLSelectElement>("#sort");
  for (const [value, label] of Object.entries(sorts)) selector.add(new Option(label, value));
  let page = 1;
  let total = 0;
  let revision = 0;
  const select = (id: string): string => element<HTMLSelectElement>(id).value;
  const boolean = (id: string): boolean | undefined => (select(id) ? select(id) === "true" : undefined);
  async function refresh(): Promise<void> {
    const requested = ++revision;
    const identifier = element<HTMLInputElement>("#target-id").value.trim();
    const targetId = identifier ? Number(identifier) : undefined;
    if (targetId !== undefined && (!Number.isSafeInteger(targetId) || targetId < 1)) throw new Error("Bitte eine gültige Target-ID angeben.");
    const response = await client.listTargets({
      targetId,
      search: element<HTMLInputElement>("#search").value,
      freelancerId: select("#freelancer-filter") || undefined,
      telephoneStatus: select("#telephone-status") || undefined,
      invoiceStatus: select("#invoice") || undefined,
      emailApproved: boolean("#approved"),
      paid: boolean("#paid"),
      live: boolean("#live"),
      sort: Object.keys(sorts).find((value): value is TargetSort => value === select("#sort")) ?? "id",
      direction: select("#direction") === "desc" ? "desc" : "asc",
      page,
      pageSize: 50,
    });
    if (requested !== revision) return;
    total = response.total;
    if (page > 1 && (page - 1) * 50 >= total) {
      page = Math.max(1, Math.ceil(total / 50));
      await refresh();
      return;
    }
    const body = element<HTMLTableSectionElement>("#targets");
    body.replaceChildren();
    for (const target of response.items) {
      const row = body.insertRow();
      const owner = Array.from(element<HTMLSelectElement>("#freelancer-filter").options).find(
        (option) => option.value === String(target.freelancer_id),
      );
      for (const value of [
        target.id,
        target.url,
        target.contact_person,
        target.email,
        target.phone_number,
        target.freelancer_id === null ? null : (owner?.textContent ?? String(target.freelancer_id)),
        target.telephone_status,
        target.email_approved ? "Ja" : "Nein",
        target.invoice_status,
        target.paid ? "Ja" : "Nein",
        target.live ? "Ja" : "Nein",
      ])
        cell(row, value);
    }
    element("#targets-empty").hidden = total !== 0;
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
