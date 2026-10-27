import { request, type ClientOptions } from "../runtime";

export class WebsiteAccessApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async authorizeWebsite(parameters: {
    xWebsiteSlug: string;
    xWebsiteMode?: "preview" | "production";
    xWebsiteHost?: string;
    xWebsiteUri?: string;
  }): Promise<void> {
    const path = "/api/website/authorize";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.xWebsiteSlug !== undefined) headers["X-Website-Slug"] = String(parameters.xWebsiteSlug);
    if (parameters.xWebsiteMode !== undefined) headers["X-Website-Mode"] = String(parameters.xWebsiteMode);
    if (parameters.xWebsiteHost !== undefined) headers["X-Website-Host"] = String(parameters.xWebsiteHost);
    if (parameters.xWebsiteUri !== undefined) headers["X-Website-Uri"] = String(parameters.xWebsiteUri);
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
