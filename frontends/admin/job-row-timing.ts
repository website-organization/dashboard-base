import type { JobsApi } from "./generated/apis/JobsApi";
import type { JobRecord } from "./generated/models/JobRecord";
import { jobDate } from "./job-format";
import { jobTimingDisplay } from "./job-timing-display";

const displays = new WeakMap<HTMLElement, { display: ReturnType<typeof jobTimingDisplay>; field: HTMLElement }>();

export function jobRowTiming(api: JobsApi, job: JobRecord, container: HTMLElement): void {
  if (job.kind !== "BUILD" && job.kind !== "UPDATE") {
    let field = container.querySelector<HTMLElement>(".job-row-timing");
    if (!field) {
      field = document.createElement("span");
      field.className = "job-row-timing";
      container.prepend(field);
    }
    field.textContent = jobDate(job.at);
    return;
  }
  let record = displays.get(container);
  if (!record) {
    const field = document.createElement("span");
    field.className = "job-row-timing";
    container.prepend(field);
    record = { field, display: jobTimingDisplay(api, job.id, container) };
    displays.set(container, record);
  }
  const queued = !job.started_at && job.status === "PENDING" ? `Eingereiht seit ${jobDate(job.at)} · ` : "";
  record.display.bind(record.field, { started_at: job.started_at, finished_at: job.finished_at, aggregate_phases: true }, queued);
  record.display.tick();
}
