import { showError } from "../shared/elements";
import { jobDialog, type JobClients } from "./job-dialog";
import { saveState } from "./table-state";

export function jobDeepLink(clients: JobClients, changed: () => Promise<void>) {
  let refresh = (): Promise<void> => Promise.resolve();
  async function open(identifier: number): Promise<void> {
    refresh = jobDialog(clients, identifier, changed);
    await refresh();
  }
  const url = new URL(location.href);
  const identifier = url.searchParams.get("job");
  if (identifier !== null) {
    url.searchParams.delete("job");
    history.replaceState(history.state, "", url);
  }
  if (identifier && /^[1-9][0-9]{0,9}$/.test(identifier) && Number(identifier) <= 2147483647) {
    saveState("jobs-navigation", { tab: "HISTORY" });
    queueMicrotask(() => void open(Number(identifier)).catch(showError));
  }
  return { open, refresh: () => refresh() };
}
