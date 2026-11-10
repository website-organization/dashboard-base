import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { FreelancerProgress } from "../models/FreelancerProgress";
export type { FreelancerProgress };
import { request, type ClientOptions } from "../runtime";

export class ProgressApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async getProgress(
    parameters: {
      freelancerId?: number;
      from?: string;
      to?: string;
    } = {},
  ): Promise<Array<FreelancerProgress>> {
    const path = "/api/freelancers/progress";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.freelancerId !== undefined) query.set("freelancer_id", String(parameters.freelancerId));
    if (parameters.from !== undefined) query.set("from", String(parameters.from));
    if (parameters.to !== undefined) query.set("to", String(parameters.to));
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
