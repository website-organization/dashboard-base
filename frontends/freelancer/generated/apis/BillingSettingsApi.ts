import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { BillingSettingsRecord } from "../models/BillingSettingsRecord";
export type { BillingSettingsRecord };
import type { BillingSettingsRequest } from "../models/BillingSettingsRequest";
export type { BillingSettingsRequest };
import { request, type ClientOptions } from "../runtime";

export class BillingSettingsApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async getBillingSettings(): Promise<BillingSettingsRecord> {
    const path = "/api/billing-settings";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async updateBillingSettings(parameters: { billingSettingsRequest: BillingSettingsRequest }): Promise<BillingSettingsRecord> {
    const path = "/api/billing-settings";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.billingSettingsRequest;
    return request(this.options, path, "PUT", query, body, headers);
  }
}
