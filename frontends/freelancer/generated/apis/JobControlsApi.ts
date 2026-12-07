import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { CreateCustomerDemo202Response } from "../models/CreateCustomerDemo202Response";
export type { CreateCustomerDemo202Response };
import type { JobPhaseRetryRequest } from "../models/JobPhaseRetryRequest";
export type { JobPhaseRetryRequest };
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
  async cleanupJob(parameters: { jobId: number }): Promise<CreateCustomerDemo202Response> {
    const path = "/api/jobs/{job_id}/cleanup".replace("{" + "job_id" + "}", encodeURIComponent(String(parameters.jobId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "POST", query, body, headers);
  }
  async deleteGenerationJob(parameters: { jobId: number }): Promise<CreateCustomerDemo202Response> {
    const path = "/api/jobs/{job_id}".replace("{" + "job_id" + "}", encodeURIComponent(String(parameters.jobId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "DELETE", query, body, headers);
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
  async retryJobPhase(parameters: {
    jobId: number;
    number: number;
    phase: 0 | 5 | 6 | 9 | 2 | 7 | 4 | 8;
    jobPhaseRetryRequest: JobPhaseRetryRequest;
  }): Promise<CreateCustomerDemo202Response> {
    const path = "/api/jobs/{job_id}/rounds/{number}/phases/{phase}/retry"
      .replace("{" + "job_id" + "}", encodeURIComponent(String(parameters.jobId)))
      .replace("{" + "number" + "}", encodeURIComponent(String(parameters.number)))
      .replace("{" + "phase" + "}", encodeURIComponent(String(parameters.phase)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.jobPhaseRetryRequest;
    return request(this.options, path, "POST", query, body, headers);
  }
}
