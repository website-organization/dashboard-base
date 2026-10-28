import { request, type ClientOptions } from "../runtime";

export class PreviewAccessApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async openPreviewSession(parameters: { xWebsiteSlug: string; password: string; confirmation: string }): Promise<void> {
    const path = "/preview/login";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.xWebsiteSlug !== undefined) headers["X-Website-Slug"] = String(parameters.xWebsiteSlug);
    const form = new FormData();
    form.set("password", parameters.password);
    form.set("confirmation", parameters.confirmation);
    const body = form;
    return request(this.options, path, "POST", query, body, headers);
  }
  async showPreviewLogin(parameters: { xWebsiteSlug: string }): Promise<void> {
    const path = "/preview/login";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.xWebsiteSlug !== undefined) headers["X-Website-Slug"] = String(parameters.xWebsiteSlug);
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
