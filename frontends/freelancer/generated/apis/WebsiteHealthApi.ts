import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { WebsiteHealthRecord } from "../models/WebsiteHealthRecord";
export type { WebsiteHealthRecord };
import { request, type ClientOptions } from "../runtime";

export class WebsiteHealthApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async checkWebsiteHealth(parameters: { slug: string; mode?: "preview" | "production" }): Promise<WebsiteHealthRecord> {
    const path = "/api/websites/{slug}/health".replace("{" + "slug" + "}", encodeURIComponent(String(parameters.slug)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.mode !== undefined) query.set("mode", String(parameters.mode));
    const body = undefined;
    return request(this.options, path, "POST", query, body, headers);
  }
  async getWebsiteHealth(parameters: { slug: string; mode?: "preview" | "production" }): Promise<WebsiteHealthRecord> {
    const path = "/api/websites/{slug}/health".replace("{" + "slug" + "}", encodeURIComponent(String(parameters.slug)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.mode !== undefined) query.set("mode", String(parameters.mode));
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
