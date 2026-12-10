import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { CreateCustomerDemo202Response } from "../models/CreateCustomerDemo202Response";
export type { CreateCustomerDemo202Response };
import type { GetJobTestScopePlan200Response } from "../models/GetJobTestScopePlan200Response";
export type { GetJobTestScopePlan200Response };
import type { JobAcceptanceReport } from "../models/JobAcceptanceReport";
export type { JobAcceptanceReport };
import { request, type ClientOptions } from "../runtime";

export class JobPlanningApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async deleteJobPlanningReports(parameters: { jobId: number }): Promise<CreateCustomerDemo202Response> {
    const path = "/api/jobs/{job_id}/planning-reports".replace("{" + "job_id" + "}", encodeURIComponent(String(parameters.jobId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "DELETE", query, body, headers);
  }
  async getJobAcceptanceReport(parameters: {
    jobId: number;
    round?: number;
    compact?: boolean;
    phase?: 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9;
    captureSummary?: boolean;
    capturePage?: number;
  }): Promise<JobAcceptanceReport> {
    const path = "/api/jobs/{job_id}/acceptance-report".replace("{" + "job_id" + "}", encodeURIComponent(String(parameters.jobId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.round !== undefined) query.set("round", String(parameters.round));
    if (parameters.compact !== undefined) query.set("compact", String(parameters.compact));
    if (parameters.phase !== undefined) query.set("phase", String(parameters.phase));
    if (parameters.captureSummary !== undefined) query.set("capture_summary", String(parameters.captureSummary));
    if (parameters.capturePage !== undefined) query.set("capture_page", String(parameters.capturePage));
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async getJobScopePlan(parameters: { jobId: number; roundNumber: number; scopeId: string }): Promise<GetJobTestScopePlan200Response> {
    const path = "/api/jobs/{job_id}/rounds/{round_number}/planning/{scope_id}"
      .replace("{" + "job_id" + "}", encodeURIComponent(String(parameters.jobId)))
      .replace("{" + "round_number" + "}", encodeURIComponent(String(parameters.roundNumber)))
      .replace("{" + "scope_id" + "}", encodeURIComponent(String(parameters.scopeId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async getJobTestScopePlan(parameters: { jobId: number; roundNumber: number; scopeId: string }): Promise<GetJobTestScopePlan200Response> {
    const path = "/api/jobs/{job_id}/rounds/{round_number}/test-planning/{scope_id}"
      .replace("{" + "job_id" + "}", encodeURIComponent(String(parameters.jobId)))
      .replace("{" + "round_number" + "}", encodeURIComponent(String(parameters.roundNumber)))
      .replace("{" + "scope_id" + "}", encodeURIComponent(String(parameters.scopeId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
