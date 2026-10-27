import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { ImportResult } from "../models/ImportResult";
export type { ImportResult };
import { request, type ClientOptions } from "../runtime";

export class ImportsApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async importTargets(parameters: { file: Blob }): Promise<ImportResult> {
    const path = "/api/targets/import";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const form = new FormData();
    form.set("file", parameters.file);
    const body = form;
    return request(this.options, path, "POST", query, body, headers);
  }
}
