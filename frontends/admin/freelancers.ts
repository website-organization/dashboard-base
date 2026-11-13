import { unchanged } from "../shared/live-view";
import type { FreelancersApi } from "./generated/apis/FreelancersApi";
import type { ProgressApi } from "./generated/apis/ProgressApi";
import { cell, element, onAction } from "../shared/elements";
import { actionLink } from "./action-link";
import { freelancerStatistics } from "./freelancer-statistics";

export function freelancerTable(client: FreelancersApi, progress: ProgressApi, changed: () => Promise<void>): () => Promise<void> {
  let revision = 0;
  async function refresh(): Promise<void> {
    const requested = ++revision;
    const [credentials, statistics] = await Promise.all([client.listFreelancers(), progress.getProgress()]);
    if (requested !== revision) return;
    const body = element<HTMLTableSectionElement>("#freelancers");
    if (unchanged(body, [credentials, statistics])) return;
    body.replaceChildren();
    const selector = element<HTMLSelectElement>("#freelancer-filter");
    const current = selector.dataset.restoredValue ?? selector.value;
    delete selector.dataset.restoredValue;
    selector.replaceChildren(new Option("Alle", ""));
    for (const freelancer of credentials) {
      selector.add(new Option(freelancer.username, String(freelancer.id)));
      const counts = statistics.find((entry) => entry.id === freelancer.id);
      const row = body.insertRow();
      row.id = `admin-freelancer-${freelancer.id}`;
      row.insertCell().append(actionLink(freelancer.username, () => freelancerStatistics(progress, freelancer.id, freelancer.username)));
      for (const value of [
        freelancer.password,
        counts?.assigned,
        counts?.processed,
        counts?.contacted,
        counts?.approved,
        counts?.paid,
        counts ? `${counts.commission_eur} €` : null,
      ])
        cell(row, value);
    }
    selector.value = credentials.some((entry) => String(entry.id) === current) ? current : "";
    await changed();
  }
  onAction("#refresh-freelancers", refresh);
  onAction("#create-freelancer", async () => {
    await client.createFreelancer();
    await refresh();
  });
  return refresh;
}
