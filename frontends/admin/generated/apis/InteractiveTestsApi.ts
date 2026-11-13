import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { ControlInteractiveTestRequest } from "../models/ControlInteractiveTestRequest";
export type { ControlInteractiveTestRequest };
import type { InteractiveTestPage } from "../models/InteractiveTestPage";
export type { InteractiveTestPage };
import type { InteractiveTestRun } from "../models/InteractiveTestRun";
export type { InteractiveTestRun };
import type { StartInteractiveTestRequest } from "../models/StartInteractiveTestRequest";
export type { StartInteractiveTestRequest };
import { request, type ClientOptions } from "../runtime";

export class InteractiveTestsApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async controlInteractiveTest(parameters: {
    identifier: string;
    action: "continue" | "cancel" | "cleanup";
    controlInteractiveTestRequest: ControlInteractiveTestRequest;
  }): Promise<InteractiveTestRun> {
    const path = "/api/interactive-tests/runs/{identifier}/{action}"
      .replace("{" + "identifier" + "}", encodeURIComponent(String(parameters.identifier)))
      .replace("{" + "action" + "}", encodeURIComponent(String(parameters.action)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.controlInteractiveTestRequest;
    return request(this.options, path, "POST", query, body, headers);
  }
  async downloadInteractiveTestReport(parameters: { identifier: string }): Promise<Blob> {
    const path = "/api/interactive-tests/runs/{identifier}/report".replace(
      "{" + "identifier" + "}",
      encodeURIComponent(String(parameters.identifier)),
    );
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async getInteractiveTests(): Promise<InteractiveTestPage> {
    const path = "/api/interactive-tests/runs";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async startInteractiveTest(parameters: { startInteractiveTestRequest: StartInteractiveTestRequest }): Promise<InteractiveTestRun> {
    const path = "/api/interactive-tests/runs";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.startInteractiveTestRequest;
    return request(this.options, path, "POST", query, body, headers);
  }
}
