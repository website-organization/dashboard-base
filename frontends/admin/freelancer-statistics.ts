import type { ProgressApi } from "./generated/apis/ProgressApi";
import { statisticsPanel } from "../shared/statistics-panel";
import { objectDialog } from "./object-dialog";

export async function freelancerStatistics(client: ProgressApi, identifier: number, name: string): Promise<void> {
  const panel = statisticsPanel(async (range) => {
    const records = await client.getProgress({ freelancerId: identifier, ...range });
    if (records.length !== 1) throw new Error("Freelancer nicht mehr verfügbar.");
    return records[0];
  });
  objectDialog(`Statistik · ${name}`, panel.element);
  await panel.refresh();
}
