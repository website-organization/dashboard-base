import { request, type ClientOptions } from "../runtime";

export class PortalUploadsApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async downloadCustomerPortalUpload(parameters: { identifier: number }): Promise<Blob> {
    const path = "/portal/uploads/{identifier}".replace("{" + "identifier" + "}", encodeURIComponent(String(parameters.identifier)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
