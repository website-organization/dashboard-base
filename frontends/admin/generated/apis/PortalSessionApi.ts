import { request, type ClientOptions } from "../runtime";

export class PortalSessionApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async logoutCustomerPortal(parameters: { csrfToken: string }): Promise<void> {
    const path = "/portal/logout";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const form = new FormData();
    form.set("csrf_token", parameters.csrfToken);
    const body = form;
    return request(this.options, path, "POST", query, body, headers);
  }
}
