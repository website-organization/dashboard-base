import type { JobsApi } from "./generated/apis/JobsApi";
import { jobAttempts } from "./job-attempts";
import { jobDate } from "./job-format";
import { jobLazyDetails } from "./job-lazy-details";

export function jobActivityPanel(api: JobsApi, identifier: number) {
  return jobLazyDetails("Technischer Verlauf", async () => {
    const activity = await api.getJobActivity({ jobId: identifier });
    const section = document.createElement("div");
    section.append(jobAttempts(activity.attempts));
    const logs = document.createElement("details");
    logs.dataset.panelKey = "logs";
    const title = document.createElement("summary");
    title.textContent = `Technisches Protokoll (${activity.logs.length})`;
    logs.append(title);
    let rendered = false;
    logs.addEventListener("toggle", () => {
      if (!logs.open || rendered) return;
      rendered = true;
      const text = document.createElement("pre");
      text.textContent = activity.logs.map((entry) => `${jobDate(entry.created_at)}  ${entry.event}`).join("\n") || "Noch keine Einträge.";
      logs.append(text);
    });
    section.append(logs);
    return section;
  });
}
