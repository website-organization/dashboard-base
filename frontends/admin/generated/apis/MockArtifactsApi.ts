import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import { request, type ClientOptions } from "../runtime";

export class MockArtifactsApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async getMockScreenshot(parameters: { taskId: string; index: number }): Promise<Blob> {
    const path = "/api/mock-websites/browser-tasks/{task_id}/images/{index}"
      .replace("{" + "task_id" + "}", encodeURIComponent(String(parameters.taskId)))
      .replace("{" + "index" + "}", encodeURIComponent(String(parameters.index)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
