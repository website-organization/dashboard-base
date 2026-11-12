import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { E2EFullReport } from "../models/E2EFullReport";
export type { E2EFullReport };
import { request, type ClientOptions } from "../runtime";

export class E2EReportsApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async downloadE2ERunReport(parameters: { identifier: string }): Promise<E2EFullReport> {
    const path = "/api/e2e-tests/runs/{identifier}/report".replace("{" + "identifier" + "}", encodeURIComponent(String(parameters.identifier)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
