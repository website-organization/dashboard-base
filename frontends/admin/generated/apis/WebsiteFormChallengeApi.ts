import { request, type ClientOptions } from "../runtime";

export class WebsiteFormChallengeApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async showWebsiteFormChallenge(parameters: { identifier: number; key: string }): Promise<Blob> {
    const path = "/api/website/forms/{identifier}/{key}/challenge.png"
      .replace("{" + "identifier" + "}", encodeURIComponent(String(parameters.identifier)))
      .replace("{" + "key" + "}", encodeURIComponent(String(parameters.key)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
