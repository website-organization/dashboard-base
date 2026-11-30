import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { JobAcceptanceReport } from "../models/JobAcceptanceReport";
export type { JobAcceptanceReport };
import type { JobActivity } from "../models/JobActivity";
export type { JobActivity };
import type { JobDetails } from "../models/JobDetails";
export type { JobDetails };
import type { JobLogRecord } from "../models/JobLogRecord";
export type { JobLogRecord };
import type { JobPage } from "../models/JobPage";
export type { JobPage };
import type { JobRecord } from "../models/JobRecord";
export type { JobRecord };
import type { JobTiming } from "../models/JobTiming";
export type { JobTiming };
import type { OriginalEvidenceDetail } from "../models/OriginalEvidenceDetail";
export type { OriginalEvidenceDetail };
import type { OriginalEvidencePage } from "../models/OriginalEvidencePage";
export type { OriginalEvidencePage };
import type { PresentationEvidencePage } from "../models/PresentationEvidencePage";
export type { PresentationEvidencePage };
import { request, type ClientOptions } from "../runtime";

export class JobsApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async getJobAcceptanceReport(parameters: { jobId: number; round?: number }): Promise<JobAcceptanceReport> {
    const path = "/api/jobs/{job_id}/acceptance-report".replace("{" + "job_id" + "}", encodeURIComponent(String(parameters.jobId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.round !== undefined) query.set("round", String(parameters.round));
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async getJobActivity(parameters: { jobId: number }): Promise<JobActivity> {
    const path = "/api/jobs/{job_id}/activity".replace("{" + "job_id" + "}", encodeURIComponent(String(parameters.jobId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async getJobDetails(parameters: { jobId: number; compact?: boolean }): Promise<JobDetails> {
    const path = "/api/jobs/{job_id}".replace("{" + "job_id" + "}", encodeURIComponent(String(parameters.jobId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.compact !== undefined) query.set("compact", String(parameters.compact));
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
  async getJobOriginal(parameters: { jobId: number; pageIndex: number }): Promise<OriginalEvidenceDetail> {
    const path = "/api/jobs/{job_id}/originals/{page_index}"
      .replace("{" + "job_id" + "}", encodeURIComponent(String(parameters.jobId)))
      .replace("{" + "page_index" + "}", encodeURIComponent(String(parameters.pageIndex)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async getJobOriginalImage(parameters: { jobId: number; pageIndex: number; width: 1440 | 390 }): Promise<Blob> {
    const path = "/api/jobs/{job_id}/originals/{page_index}/{width}.jpg"
      .replace("{" + "job_id" + "}", encodeURIComponent(String(parameters.jobId)))
      .replace("{" + "page_index" + "}", encodeURIComponent(String(parameters.pageIndex)))
      .replace("{" + "width" + "}", encodeURIComponent(String(parameters.width)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async getJobPresentationImage(parameters: { jobId: number; pageIndex: number; captureSha256: string }): Promise<Blob> {
    const path = "/api/jobs/{job_id}/originals/{page_index}/presentations/{capture_sha256}.jpg"
      .replace("{" + "job_id" + "}", encodeURIComponent(String(parameters.jobId)))
      .replace("{" + "page_index" + "}", encodeURIComponent(String(parameters.pageIndex)))
      .replace("{" + "capture_sha256" + "}", encodeURIComponent(String(parameters.captureSha256)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async getJobTiming(parameters: { jobId: number }): Promise<JobTiming> {
    const path = "/api/jobs/{job_id}/timing".replace("{" + "job_id" + "}", encodeURIComponent(String(parameters.jobId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async listJobOriginals(parameters: { jobId: number; page?: number; pageSize?: 10 | 20 | 50 }): Promise<OriginalEvidencePage> {
    const path = "/api/jobs/{job_id}/originals".replace("{" + "job_id" + "}", encodeURIComponent(String(parameters.jobId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.page !== undefined) query.set("page", String(parameters.page));
    if (parameters.pageSize !== undefined) query.set("page_size", String(parameters.pageSize));
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async listJobPresentations(parameters: {
    jobId: number;
    pageIndex: number;
    page?: number;
    pageSize?: 10 | 20 | 50;
  }): Promise<PresentationEvidencePage> {
    const path = "/api/jobs/{job_id}/originals/{page_index}/presentations"
      .replace("{" + "job_id" + "}", encodeURIComponent(String(parameters.jobId)))
      .replace("{" + "page_index" + "}", encodeURIComponent(String(parameters.pageIndex)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.page !== undefined) query.set("page", String(parameters.page));
    if (parameters.pageSize !== undefined) query.set("page_size", String(parameters.pageSize));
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
