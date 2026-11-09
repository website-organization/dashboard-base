import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import { request, type ClientOptions } from "../runtime";

export class PortalPagesApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async launchCustomerPreview(): Promise<ApiProblem> {
    const path = "/portal/preview";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async showCustomerPortal(): Promise<string> {
    const path = "/portal";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
