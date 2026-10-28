import { request, type ClientOptions } from "../runtime";

export class DemoLifecycleApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async authorizeDemoRetirement(parameters: { operation: string }): Promise<void> {
    const path = "/api/demo-retirements/{operation}/authorize".replace("{" + "operation" + "}", encodeURIComponent(String(parameters.operation)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
