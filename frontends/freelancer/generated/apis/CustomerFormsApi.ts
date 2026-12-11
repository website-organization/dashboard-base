import type { CustomerFormSubmission } from "../models/CustomerFormSubmission";
export type { CustomerFormSubmission };
import { request, type ClientOptions } from "../runtime";

export class CustomerFormsApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async submitCustomerForm(parameters: { key: string; customerFormSubmission: CustomerFormSubmission }): Promise<void> {
    const path = "/api/website/contact";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.key !== undefined) query.set("key", String(parameters.key));
    const body = parameters.customerFormSubmission;
    return request(this.options, path, "POST", query, body, headers);
  }
}
