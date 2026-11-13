import { unchanged } from "../shared/live-view";
import type { TargetsApi } from "./generated/apis/TargetsApi";
import { element, onAction, showError } from "../shared/elements";
import { tablePageSize, tableState } from "./table-state";
import { sectionNavigation } from "./section-navigation";
import { leadPanels } from "./target-layout";
import { leadColumns, leadRow, type LeadWorkflow } from "./lead-row";

type TargetSort = NonNullable<NonNullable<Parameters<TargetsApi["listTargets"]>[0]>["sort"]>;

export function targetTable(client: TargetsApi): () => Promise<void> {
  const sorts: Partial<Record<TargetSort, string>> = {
    id: "Lead-ID",
    url: "Website",
    contact_person: "Kontaktperson",
    email: "E-Mail",
    phone_number: "Telefon",
    freelancer_id: "Bearbeiter-ID",
    freelancer_username: "Bearbeitername",
    telephone_status: "Anrufstatus",
    invoice_status: "Rechnungsstatus",
    paid: "Bezahlt",
    live: "Live",
  };
  const selector = element<HTMLSelectElement>("#sort");
  for (const [value, label] of Object.entries(sorts)) selector.add(new Option(label, value));
  const saved = tableState("targets", [
    "#target-id",
    "#search",
    "#freelancer-filter",
    "#telephone-status",
    "#invoice",
    "#paid",
    "#live",
    "#sort",
    "#direction",
    "#target-size",
  ]);
  let page = saved.page;
  let total = 0;
  let revision = 0;
  let workflow: LeadWorkflow = "UNASSIGNED";
  const select = (id: string): string => element<HTMLSelectElement>(id).value;
  const boolean = (id: string): boolean | undefined => (select(id) ? select(id) === "true" : undefined);
  async function refresh(): Promise<void> {
    const requested = ++revision;
    const size = tablePageSize("#target-size");
    const identifier = element<HTMLInputElement>("#target-id").value.trim();
    const targetId = identifier ? Number(identifier) : undefined;
    if (targetId !== undefined && (!Number.isSafeInteger(targetId) || targetId < 1)) throw new Error("Bitte eine gültige Lead-ID angeben.");
    const response = await client.listTargets({
      targetId,
      workflow,
      search: element<HTMLInputElement>("#search").value,
      freelancerId: select("#freelancer-filter") || undefined,
      telephoneStatus: select("#telephone-status") || undefined,
      invoiceStatus: select("#invoice") || undefined,
      paid: boolean("#paid"),
      live: boolean("#live"),
      sort: Object.keys(sorts).find((value): value is TargetSort => value === select("#sort")) ?? "id",
      direction: select("#direction") === "desc" ? "desc" : "asc",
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
    const body = element<HTMLTableSectionElement>("#targets");
    if (unchanged(body, [workflow, page, size, response, element("#freelancer-filter").textContent])) return;
    body.replaceChildren();
    for (const target of response.items) {
      const row = body.insertRow();
      row.id = `admin-lead-${target.id}`;
      const owner = Array.from(element<HTMLSelectElement>("#freelancer-filter").options).find(
        (option) => option.value === String(target.freelancer_id),
      );
      leadRow(row, target, workflow, owner?.textContent ?? undefined);
    }
    element("#targets-empty").hidden = total !== 0;
    element("#page").textContent = `Seite ${page} von ${Math.max(1, Math.ceil(total / size))} · ${total} Leads`;
    element<HTMLButtonElement>("#previous").disabled = page === 1;
    element<HTMLButtonElement>("#next").disabled = page * size >= total;
    saved.save(page);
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
    if (page * tablePageSize("#target-size") < total) page++;
    await refresh();
  });
  let ready = false;
  sectionNavigation("leads", leadPanels, (id) => {
    if (id !== "UNASSIGNED" && id !== "ASSIGNED" && id !== "PROCESSED") return;
    workflow = id;
    element(`#leads-panel-${id}`).append(element("#lead-list"));
    element("#lead-section-title").textContent = leadPanels.find((panel) => panel.id === id)?.label ?? "Leads";
    const headings = leadColumns(workflow).map((label) => {
      const heading = document.createElement("th");
      heading.scope = "col";
      heading.textContent = label;
      return heading;
    });
    element("#lead-columns").replaceChildren(...headings);
    if (ready) {
      page = 1;
      void refresh().catch(showError);
    }
  });
  ready = true;
  return refresh;
}
