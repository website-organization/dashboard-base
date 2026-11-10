import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { WebsitePage } from "../models/WebsitePage";
export type { WebsitePage };
import { request, type ClientOptions } from "../runtime";

export class WebsiteInventoryApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async listWebsites(
    parameters: {
      view?: "preview" | "live";
      slug?: string;
      search?: string;
      mode?: "DEMO" | "PREVIEW" | "LIVE" | "UNPUBLISHED";
      publicationStatus?:
        | "PUBLISHED"
        | "READY"
        | "REVIEW_PENDING"
        | "PUBLICATION_PENDING"
        | "BUILD_PENDING"
        | "FAILED"
        | "NOT_PUBLISHED"
        | "LIVE"
        | "EXPIRED"
        | "RETIRED";
      sort?: "slug" | "name" | "mode" | "publication_status" | "published_at" | "live_published_at" | "health_status" | "health_checked_at";
      direction?: "asc" | "desc";
      page?: number;
      pageSize?: 10 | 20 | 50;
    } = {},
  ): Promise<WebsitePage> {
    const path = "/api/websites";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.view !== undefined) query.set("view", String(parameters.view));
    if (parameters.slug !== undefined) query.set("slug", String(parameters.slug));
    if (parameters.search !== undefined) query.set("search", String(parameters.search));
    if (parameters.mode !== undefined) query.set("mode", String(parameters.mode));
    if (parameters.publicationStatus !== undefined) query.set("publication_status", String(parameters.publicationStatus));
    if (parameters.sort !== undefined) query.set("sort", String(parameters.sort));
    if (parameters.direction !== undefined) query.set("direction", String(parameters.direction));
    if (parameters.page !== undefined) query.set("page", String(parameters.page));
    if (parameters.pageSize !== undefined) query.set("page_size", String(parameters.pageSize));
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
