import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { WebsiteReviewAccess } from "../models/WebsiteReviewAccess";
export type { WebsiteReviewAccess };
import { request, type ClientOptions } from "../runtime";

export class WebsiteReviewApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async grantWebsiteReview(parameters: { slug: string }): Promise<WebsiteReviewAccess> {
    const path = "/api/websites/{slug}/review-access".replace("{" + "slug" + "}", encodeURIComponent(String(parameters.slug)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "POST", query, body, headers);
  }
}
