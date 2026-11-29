import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { CreateCustomerDemo202Response } from "../models/CreateCustomerDemo202Response";
export type { CreateCustomerDemo202Response };
import { request, type ClientOptions } from "../runtime";

export class JobControlsApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async cancelJob(parameters: { jobId: number }): Promise<CreateCustomerDemo202Response> {
    const path = "/api/jobs/{job_id}/cancel".replace("{" + "job_id" + "}", encodeURIComponent(String(parameters.jobId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "POST", query, body, headers);
  }
  async pauseJob(parameters: { jobId: number }): Promise<CreateCustomerDemo202Response> {
    const path = "/api/jobs/{job_id}/pause".replace("{" + "job_id" + "}", encodeURIComponent(String(parameters.jobId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "POST", query, body, headers);
  }
  async resumeJob(parameters: { jobId: number }): Promise<CreateCustomerDemo202Response> {
    const path = "/api/jobs/{job_id}/resume".replace("{" + "job_id" + "}", encodeURIComponent(String(parameters.jobId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "POST", query, body, headers);
  }
}
