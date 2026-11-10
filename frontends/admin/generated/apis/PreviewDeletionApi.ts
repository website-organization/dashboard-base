import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { DeleteWebsitePreviewRequest } from "../models/DeleteWebsitePreviewRequest";
export type { DeleteWebsitePreviewRequest };
import type { JobRecord } from "../models/JobRecord";
export type { JobRecord };
import { request, type ClientOptions } from "../runtime";

export class PreviewDeletionApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async deleteWebsitePreview(parameters: { slug: string; deleteWebsitePreviewRequest: DeleteWebsitePreviewRequest }): Promise<JobRecord> {
    const path = "/api/websites/{slug}/preview/delete".replace("{" + "slug" + "}", encodeURIComponent(String(parameters.slug)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.deleteWebsitePreviewRequest;
    return request(this.options, path, "POST", query, body, headers);
  }
}
