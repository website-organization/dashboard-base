import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import { request, type ClientOptions } from "../runtime";

export class AdminTestEvidenceApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async getAdminTestScreenshot(parameters: { identifier: number; index: number }): Promise<Blob> {
    const path = "/api/tests/runs/{identifier}/images/{index}"
      .replace("{" + "identifier" + "}", encodeURIComponent(String(parameters.identifier)))
      .replace("{" + "index" + "}", encodeURIComponent(String(parameters.index)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
