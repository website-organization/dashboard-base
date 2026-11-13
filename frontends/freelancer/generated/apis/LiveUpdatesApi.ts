import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import { request, type ClientOptions } from "../runtime";

export class LiveUpdatesApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async streamLiveChanges(
    parameters: {
      customer?: string;
    } = {},
  ): Promise<string> {
    const path = "/api/live";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.customer !== undefined) query.set("customer", String(parameters.customer));
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
