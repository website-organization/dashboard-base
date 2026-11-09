import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { PortalSubmission } from "../models/PortalSubmission";
export type { PortalSubmission };
import { request, type ClientOptions } from "../runtime";

export class PortalUpdatesApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async createCustomerPortalUpdate(parameters: {
    csrfToken: string;
    requestKey: string;
    prompt: string;
    replyTo?: string;
    attachments?: Array<Blob>;
  }): Promise<PortalSubmission> {
    const path = "/portal/updates";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const form = new FormData();
    form.set("csrf_token", parameters.csrfToken);
    form.set("request_key", parameters.requestKey);
    form.set("prompt", parameters.prompt);
    if (parameters.replyTo !== undefined) form.set("reply_to", parameters.replyTo);
    for (const value of parameters.attachments ?? []) form.append("attachments", value);
    const body = form;
    return request(this.options, path, "POST", query, body, headers);
  }
}
