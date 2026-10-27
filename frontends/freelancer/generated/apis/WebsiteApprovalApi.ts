import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { WebsiteApproval } from "../models/WebsiteApproval";
export type { WebsiteApproval };
import type { WebsiteApprovalRequest } from "../models/WebsiteApprovalRequest";
export type { WebsiteApprovalRequest };
import { request, type ClientOptions } from "../runtime";

export class WebsiteApprovalApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async approveWebsitePreview(parameters: { slug: string; websiteApprovalRequest: WebsiteApprovalRequest }): Promise<WebsiteApproval> {
    const path = "/api/websites/{slug}/approval".replace("{" + "slug" + "}", encodeURIComponent(String(parameters.slug)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.websiteApprovalRequest;
    return request(this.options, path, "POST", query, body, headers);
  }
  async getWebsiteApproval(parameters: { slug: string }): Promise<WebsiteApproval> {
    const path = "/api/websites/{slug}/approval".replace("{" + "slug" + "}", encodeURIComponent(String(parameters.slug)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
