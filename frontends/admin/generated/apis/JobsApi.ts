import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { JobLogRecord } from "../models/JobLogRecord";
export type { JobLogRecord };
import type { JobRecord } from "../models/JobRecord";
export type { JobRecord };
import { request, type ClientOptions } from "../runtime";

export class JobsApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async getJobLogs(parameters: { jobId: number }): Promise<Array<JobLogRecord>> {
    const path = "/api/jobs/{job_id}/logs".replace("{" + "job_id" + "}", encodeURIComponent(String(parameters.jobId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async listJobs(): Promise<Array<JobRecord>> {
    const path = "/api/jobs";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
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
