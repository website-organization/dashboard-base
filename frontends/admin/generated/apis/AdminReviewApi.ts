import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import { request, type ClientOptions } from "../runtime";

export class AdminReviewApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async openAdminReview(parameters: { code: string }): Promise<ApiProblem> {
    const path = "/api/admin/reviews/{code}/open".replace("{" + "code" + "}", encodeURIComponent(String(parameters.code)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
