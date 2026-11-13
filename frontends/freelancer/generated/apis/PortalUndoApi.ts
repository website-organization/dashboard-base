import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { PortalSubmission } from "../models/PortalSubmission";
export type { PortalSubmission };
import { request, type ClientOptions } from "../runtime";

export class PortalUndoApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async undoCustomerPortalPreview(parameters: { csrfToken: string; confirmationToken: string; confirmed: boolean }): Promise<PortalSubmission> {
    const path = "/portal/undo";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const form = new FormData();
    form.set("csrf_token", parameters.csrfToken);
    form.set("confirmation_token", parameters.confirmationToken);
    form.set("confirmed", String(parameters.confirmed));
    const body = form;
    return request(this.options, path, "POST", query, body, headers);
  }
}
