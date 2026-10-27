import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { Health } from "../models/Health";
export type { Health };
import { request, type ClientOptions } from "../runtime";

export class HealthApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async getHealth(): Promise<Health> {
    const path = "/api/health";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
