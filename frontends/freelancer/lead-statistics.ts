import type { ProgressApi } from "./generated/apis/ProgressApi";
import { element, showError } from "../shared/elements";
import { statisticsPanel } from "../shared/statistics-panel";

export function leadStatistics(client: ProgressApi): () => void {
  const dialog = element<HTMLDialogElement>("#statistics-dialog");
  const panel = statisticsPanel(async (range) => {
    const records = await client.getProgress(range);
    if (records.length !== 1) throw new Error("Eigene Statistik nicht mehr verfügbar.");
    return records[0];
  });
  element("#statistics-chart").replaceChildren(panel.element);
  function refresh(): void {
    if (dialog.open) void panel.refresh().catch(showError);
  }
  element("#processed-leads").addEventListener("click", () => {
    if (!dialog.open) dialog.showModal();
    refresh();
  });
  element("#close-statistics").addEventListener("click", () => dialog.close());
  return refresh;
}
