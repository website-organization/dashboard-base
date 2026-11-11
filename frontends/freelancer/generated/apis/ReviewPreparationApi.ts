import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import { request, type ClientOptions } from "../runtime";

export class ReviewPreparationApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async changeAdminDemo(parameters: { code: string; csrfToken: string; buildId: string; requestKey: string; prompt: string }): Promise<ApiProblem> {
    const path = "/portal/review/{code}/changes".replace("{" + "code" + "}", encodeURIComponent(String(parameters.code)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const form = new FormData();
    form.set("csrf_token", parameters.csrfToken);
    form.set("build_id", parameters.buildId);
    form.set("request_key", parameters.requestKey);
    form.set("prompt", parameters.prompt);
    const body = form;
    return request(this.options, path, "POST", query, body, headers);
  }
  async startAdminDemoBuild(parameters: { code: string; csrfToken: string; buildId: string }): Promise<ApiProblem> {
    const path = "/portal/review/{code}/build".replace("{" + "code" + "}", encodeURIComponent(String(parameters.code)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const form = new FormData();
    form.set("csrf_token", parameters.csrfToken);
    form.set("build_id", parameters.buildId);
    const body = form;
    return request(this.options, path, "POST", query, body, headers);
  }
}
