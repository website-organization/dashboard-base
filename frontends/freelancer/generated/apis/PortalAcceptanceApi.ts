import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { PortalAccepted } from "../models/PortalAccepted";
export type { PortalAccepted };
import { request, type ClientOptions } from "../runtime";

export class PortalAcceptanceApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async acceptCustomerPortalPreview(parameters: { csrfToken: string; confirmationToken: string; confirmed: boolean }): Promise<PortalAccepted> {
    const path = "/portal/accept";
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
