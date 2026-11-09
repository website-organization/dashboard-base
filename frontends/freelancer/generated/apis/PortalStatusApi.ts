import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { PortalState } from "../models/PortalState";
export type { PortalState };
import { request, type ClientOptions } from "../runtime";

export class PortalStatusApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async getCustomerPortalState(): Promise<PortalState> {
    const path = "/portal/state";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
