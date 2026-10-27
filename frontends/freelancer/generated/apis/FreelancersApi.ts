import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { FreelancerCredentials } from "../models/FreelancerCredentials";
export type { FreelancerCredentials };
import { request, type ClientOptions } from "../runtime";

export class FreelancersApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async createFreelancer(): Promise<FreelancerCredentials> {
    const path = "/api/freelancers";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "POST", query, body, headers);
  }
  async listFreelancers(): Promise<Array<FreelancerCredentials>> {
    const path = "/api/freelancers";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
