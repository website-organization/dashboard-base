import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { OfferSettingsRecord } from "../models/OfferSettingsRecord";
export type { OfferSettingsRecord };
import type { OfferSettingsRequest } from "../models/OfferSettingsRequest";
export type { OfferSettingsRequest };
import { request, type ClientOptions } from "../runtime";

export class OfferSettingsApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async getOfferSettings(): Promise<OfferSettingsRecord> {
    const path = "/api/offer-settings";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async updateOfferSettings(parameters: { offerSettingsRequest: OfferSettingsRequest }): Promise<OfferSettingsRecord> {
    const path = "/api/offer-settings";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.offerSettingsRequest;
    return request(this.options, path, "PUT", query, body, headers);
  }
}
