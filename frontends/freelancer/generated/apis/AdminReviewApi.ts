import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import { request, type ClientOptions } from "../runtime";

export class AdminReviewApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async openAdminReview(parameters: { code: string; destination?: "review" | "preview" | "original"; mobile?: "1" }): Promise<ApiProblem> {
    const path = "/api/admin/reviews/{code}/open".replace("{" + "code" + "}", encodeURIComponent(String(parameters.code)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.destination !== undefined) query.set("destination", String(parameters.destination));
    if (parameters.mobile !== undefined) query.set("mobile", String(parameters.mobile));
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
