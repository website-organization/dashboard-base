import { request, type ClientOptions } from "../runtime";

export class PortalLoginApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async loginCustomerPortal(parameters: { customerCode: string; csrfToken: string }): Promise<void> {
    const path = "/portal/login";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const form = new FormData();
    form.set("customer_code", parameters.customerCode);
    form.set("csrf_token", parameters.csrfToken);
    const body = form;
    return request(this.options, path, "POST", query, body, headers);
  }
  async showCustomerPortalLogin(): Promise<string> {
    const path = "/portal/login";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
