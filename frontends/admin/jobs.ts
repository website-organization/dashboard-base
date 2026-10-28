import type { JobsApi } from "./generated/apis/JobsApi";
import { cell, element, onAction } from "../shared/elements";
import { mailError } from "./mail-errors";

export function jobTable(client: JobsApi): () => Promise<void> {
  let revision = 0;
  let logRevision = 0;
  async function refresh(): Promise<void> {
    const requested = ++revision;
    const records = await client.listJobs();
    if (requested !== revision) return;
    const body = element<HTMLTableSectionElement>("#jobs");
    body.replaceChildren();
    for (const job of records) {
      const row = body.insertRow();
      for (const value of [job.id, job.kind, job.status, job.attempts, mailError(job.last_error)]) cell(row, value);
      const actions = row.insertCell();
      const logs = document.createElement("button");
      logs.type = "button";
      logs.className = "secondary";
      logs.textContent = "Protokoll";
      logs.id = `job-log-${job.id}`;
      actions.append(logs);
      onAction(`#${logs.id}`, async () => {
        const requested = ++logRevision;
        const entries = await client.getJobLogs({ jobId: job.id });
        if (requested !== logRevision) return;
        element("#job-log").textContent = `Auftrag ${job.id}\n` + entries.map((entry) => `${entry.created_at}  ${entry.event}`).join("\n");
      });
      if (job.status === "FAILED") {
        const retry = document.createElement("button");
        retry.type = "button";
        retry.textContent = "Erneut starten";
        retry.id = `job-retry-${job.id}`;
        actions.append(retry);
        onAction(`#${retry.id}`, async () => {
          await client.retryJob({ jobId: job.id });
          await refresh();
        });
      }
    }
  }
  onAction("#refresh-jobs", refresh);
  return refresh;
}
