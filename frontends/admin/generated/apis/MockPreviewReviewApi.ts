import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { EnterMockPreview200Response } from "../models/EnterMockPreview200Response";
export type { EnterMockPreview200Response };
import { request, type ClientOptions } from "../runtime";

export class MockPreviewReviewApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async enterMockPreview(parameters: { taskId: string; body: object }): Promise<EnterMockPreview200Response> {
    const path = "/api/mock-websites/browser-tasks/{task_id}/preview-entry".replace(
      "{" + "task_id" + "}",
      encodeURIComponent(String(parameters.taskId)),
    );
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.body;
    return request(this.options, path, "POST", query, body, headers);
  }
}
