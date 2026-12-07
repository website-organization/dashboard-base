import { showError } from "../shared/elements";
import { jobDialog, type JobClients } from "./job-dialog";
import { savedState, saveState } from "./table-state";

export function jobDeepLink(clients: JobClients, changed: () => Promise<void>) {
  let refresh = (): Promise<void> => Promise.resolve();
  async function open(identifier: number): Promise<void> {
    refresh = jobDialog(clients, identifier, changed);
    await refresh();
  }
  const identifier = new URLSearchParams(location.search).get("job");
  if (identifier && /^[1-9][0-9]{0,9}$/.test(identifier) && Number(identifier) <= 2147483647) {
    saveState("jobs-navigation", { tab: "HISTORY" });
    saveState("jobs", { ...savedState("jobs"), page: 1, "#job-search": identifier, "#job-result": "ALL" });
    queueMicrotask(() => void open(Number(identifier)).catch(showError));
  }
  return { open, refresh: () => refresh() };
}
