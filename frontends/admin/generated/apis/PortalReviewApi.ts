import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import { request, type ClientOptions } from "../runtime";

export class PortalReviewApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async approveAdminPreviewReview(parameters: {
    code: string;
    csrfToken: string;
    buildId: string;
    commit: string;
    sequence: string;
    confirmed: string;
  }): Promise<ApiProblem> {
    const path = "/portal/review/{code}/approve".replace("{" + "code" + "}", encodeURIComponent(String(parameters.code)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const form = new FormData();
    form.set("csrf_token", parameters.csrfToken);
    form.set("build_id", parameters.buildId);
    form.set("commit", parameters.commit);
    form.set("sequence", parameters.sequence);
    form.set("confirmed", parameters.confirmed);
    const body = form;
    return request(this.options, path, "POST", query, body, headers);
  }
  async launchAdminPreviewReview(parameters: { code: string }): Promise<ApiProblem> {
    const path = "/portal/review/{code}/preview".replace("{" + "code" + "}", encodeURIComponent(String(parameters.code)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async loginAdminPreviewReview(parameters: { code: string; password: string; csrfToken: string }): Promise<ApiProblem> {
    const path = "/portal/review/{code}/login".replace("{" + "code" + "}", encodeURIComponent(String(parameters.code)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const form = new FormData();
    form.set("password", parameters.password);
    form.set("csrf_token", parameters.csrfToken);
    const body = form;
    return request(this.options, path, "POST", query, body, headers);
  }
  async showAdminPreviewReview(parameters: { code: string }): Promise<string> {
    const path = "/portal/review/{code}".replace("{" + "code" + "}", encodeURIComponent(String(parameters.code)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
