import { liveView } from "../shared/live-view";
import type { ProgressApi } from "./generated/apis/ProgressApi";
import { statisticsPanel } from "../shared/statistics-panel";
import { objectDialog } from "./object-dialog";

export async function freelancerStatistics(client: ProgressApi, identifier: number, name: string): Promise<void> {
  const panel = statisticsPanel(async (range) => {
    const records = await client.getProgress({ freelancerId: identifier, ...range });
    if (records.length !== 1) throw new Error("Freelancer nicht mehr verfügbar.");
    const heading = dialog.querySelector("h2");
    if (heading) heading.textContent = `Statistik · ${records[0].username}`;
    return records[0];
  });
  const dialog = objectDialog(`Statistik · ${name}`, panel.element);
  liveView({
    element: dialog,
    tables: ["targets", "lead_assignments", "lead_decisions", "invoices", "payments", "customers", "users"],
    refresh: panel.refresh,
  });
  await panel.refresh();
}
