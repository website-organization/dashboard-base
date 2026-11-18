import { request, type ClientOptions } from "../runtime";

export class WebsiteFormReceiptApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async showWebsiteFormReceipt(parameters: { identifier: number; key: string; nonce: string }): Promise<string> {
    const path = "/api/website/forms/{identifier}/{key}/receipt/{nonce}"
      .replace("{" + "identifier" + "}", encodeURIComponent(String(parameters.identifier)))
      .replace("{" + "key" + "}", encodeURIComponent(String(parameters.key)))
      .replace("{" + "nonce" + "}", encodeURIComponent(String(parameters.nonce)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
