import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { FreelancerProgress } from "../models/FreelancerProgress";
export type { FreelancerProgress };
import { request, type ClientOptions } from "../runtime";

export class ProgressApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async getProgress(): Promise<Array<FreelancerProgress>> {
    const path = "/api/freelancers/progress";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
