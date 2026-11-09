import { request, type ClientOptions } from "../runtime";

export class PortalRequestsApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async submitCustomerPortalRequest(parameters: { csrfToken: string; requestKey: string; prompt: string; attachments?: Array<Blob> }): Promise<void> {
    const path = "/portal/requests";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const form = new FormData();
    form.set("csrf_token", parameters.csrfToken);
    form.set("request_key", parameters.requestKey);
    form.set("prompt", parameters.prompt);
    for (const value of parameters.attachments ?? []) form.append("attachments", value);
    const body = form;
    return request(this.options, path, "POST", query, body, headers);
  }
}
