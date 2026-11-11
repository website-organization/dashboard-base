import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { JobDetails } from "../models/JobDetails";
export type { JobDetails };
import type { JobLogRecord } from "../models/JobLogRecord";
export type { JobLogRecord };
import type { JobPage } from "../models/JobPage";
export type { JobPage };
import type { JobRecord } from "../models/JobRecord";
export type { JobRecord };
import { request, type ClientOptions } from "../runtime";

export class JobsApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async getJobDetails(parameters: { jobId: number }): Promise<JobDetails> {
    const path = "/api/jobs/{job_id}".replace("{" + "job_id" + "}", encodeURIComponent(String(parameters.jobId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async getJobLogs(parameters: { jobId: number }): Promise<Array<JobLogRecord>> {
    const path = "/api/jobs/{job_id}/logs".replace("{" + "job_id" + "}", encodeURIComponent(String(parameters.jobId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async listJobs(
    parameters: {
      view?: "RUNNING" | "WAITING" | "FAILED" | "HISTORY";
      includeSystem?: boolean;
      result?: "ALL" | "DONE" | "FAILED" | "CANCELLED";
      search?: string;
      page?: number;
      pageSize?: 10 | 20 | 50;
    } = {},
  ): Promise<JobPage> {
    const path = "/api/jobs";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.view !== undefined) query.set("view", String(parameters.view));
    if (parameters.includeSystem !== undefined) query.set("include_system", String(parameters.includeSystem));
    if (parameters.result !== undefined) query.set("result", String(parameters.result));
    if (parameters.search !== undefined) query.set("search", String(parameters.search));
    if (parameters.page !== undefined) query.set("page", String(parameters.page));
    if (parameters.pageSize !== undefined) query.set("page_size", String(parameters.pageSize));
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async retryJob(parameters: { jobId: number }): Promise<JobRecord> {
    const path = "/api/jobs/{job_id}/retry".replace("{" + "job_id" + "}", encodeURIComponent(String(parameters.jobId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "POST", query, body, headers);
  }
}
