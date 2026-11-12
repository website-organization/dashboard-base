import type { AdminTestCatalog } from "../models/AdminTestCatalog";
export type { AdminTestCatalog };
import type { AdminTestRun } from "../models/AdminTestRun";
export type { AdminTestRun };
import type { AdminTestRunRequest } from "../models/AdminTestRunRequest";
export type { AdminTestRunRequest };
import type { AdminUnitHistory } from "../models/AdminUnitHistory";
export type { AdminUnitHistory };
import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { TestCancellationRequest } from "../models/TestCancellationRequest";
export type { TestCancellationRequest };
import { request, type ClientOptions } from "../runtime";

export class AdminTestsApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async cancelAdminTest(parameters: { identifier: number; testCancellationRequest: TestCancellationRequest }): Promise<AdminTestRun> {
    const path = "/api/tests/runs/{identifier}/cancel".replace("{" + "identifier" + "}", encodeURIComponent(String(parameters.identifier)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.testCancellationRequest;
    return request(this.options, path, "POST", query, body, headers);
  }
  async getAdminTests(): Promise<AdminTestCatalog> {
    const path = "/api/tests";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async getAdminUnitHistory(
    parameters: {
      page?: number;
      pageSize?: 10 | 20 | 50;
    } = {},
  ): Promise<AdminUnitHistory> {
    const path = "/api/tests/history";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.page !== undefined) query.set("page", String(parameters.page));
    if (parameters.pageSize !== undefined) query.set("page_size", String(parameters.pageSize));
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async startAdminTest(parameters: { adminTestRunRequest: AdminTestRunRequest }): Promise<AdminTestRun> {
    const path = "/api/tests/runs";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.adminTestRunRequest;
    return request(this.options, path, "POST", query, body, headers);
  }
}
