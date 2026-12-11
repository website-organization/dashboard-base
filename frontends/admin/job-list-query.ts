import { element } from "../shared/elements";
import type { JobsApi } from "./generated/apis/JobsApi";
import type { jobViews } from "./job-layout";
import { tablePageSize } from "./table-state";

export function jobListQuery(view: keyof typeof jobViews, page: number): NonNullable<Parameters<JobsApi["listJobs"]>[0]> {
  const result = element<HTMLSelectElement>("#job-result").value;
  return {
    view,
    page,
    pageSize: tablePageSize("#job-size"),
    search: element<HTMLInputElement>("#job-search").value,
    includeSystem: element<HTMLInputElement>("#job-system").checked,
    result: result === "DONE" || result === "COMPLETED" || result === "FAILED" || result === "CANCELLED" ? result : "ALL",
  };
}
