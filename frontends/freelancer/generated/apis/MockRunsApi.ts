import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { MockRunRecord } from "../models/MockRunRecord";
export type { MockRunRecord };
import type { MockRunRequest } from "../models/MockRunRequest";
export type { MockRunRequest };
import type { MockRunStatus } from "../models/MockRunStatus";
export type { MockRunStatus };
import type { TestCancellationRequest } from "../models/TestCancellationRequest";
export type { TestCancellationRequest };
import { request, type ClientOptions } from "../runtime";

export class MockRunsApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async cancelMockRun(parameters: { runId: string; testCancellationRequest: TestCancellationRequest }): Promise<MockRunRecord> {
    const path = "/api/mock-websites/runs/{run_id}/cancel".replace("{" + "run_id" + "}", encodeURIComponent(String(parameters.runId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.testCancellationRequest;
    return request(this.options, path, "POST", query, body, headers);
  }
  async getMockRuns(): Promise<MockRunStatus> {
    const path = "/api/mock-websites/runs";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async startMockRun(parameters: { mockRunRequest: MockRunRequest }): Promise<MockRunRecord> {
    const path = "/api/mock-websites/runs";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.mockRunRequest;
    return request(this.options, path, "POST", query, body, headers);
  }
}
