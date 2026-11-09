import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { MockWebsiteCatalog } from "../models/MockWebsiteCatalog";
export type { MockWebsiteCatalog };
import { request, type ClientOptions } from "../runtime";

export class MockWebsitesApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async getMockWebsites(): Promise<MockWebsiteCatalog> {
    const path = "/api/mock-websites";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async setupMockWebsites(parameters: { body: object }): Promise<MockWebsiteCatalog> {
    const path = "/api/mock-websites/setup";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.body;
    return request(this.options, path, "POST", query, body, headers);
  }
}
