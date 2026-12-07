import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import { request, type ClientOptions } from "../runtime";

export class JobMediaApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async getJobMediaImage(parameters: { buildId: number; mediumId: string; variant: string; thumbnail?: boolean }): Promise<Blob> {
    const path = "/api/jobs/website-builds/{build_id}/media/{medium_id}/{variant}"
      .replace("{" + "build_id" + "}", encodeURIComponent(String(parameters.buildId)))
      .replace("{" + "medium_id" + "}", encodeURIComponent(String(parameters.mediumId)))
      .replace("{" + "variant" + "}", encodeURIComponent(String(parameters.variant)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.thumbnail !== undefined) query.set("thumbnail", String(parameters.thumbnail));
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
