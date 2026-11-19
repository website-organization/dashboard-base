import { request, type ClientOptions } from "../runtime";

export class WebsiteFormVerificationApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async verifyWebsiteForm(parameters: { identifier: number; key: string; requestBody: { [key: string]: string } }): Promise<string> {
    const path = "/api/website/forms/{identifier}/{key}/verify"
      .replace("{" + "identifier" + "}", encodeURIComponent(String(parameters.identifier)))
      .replace("{" + "key" + "}", encodeURIComponent(String(parameters.key)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.requestBody;
    return request(this.options, path, "POST", query, body, headers);
  }
}
