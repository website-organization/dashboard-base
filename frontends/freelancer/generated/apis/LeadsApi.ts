import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { LeadStatusRequest } from "../models/LeadStatusRequest";
export type { LeadStatusRequest };
import type { LeadStatusResult } from "../models/LeadStatusResult";
export type { LeadStatusResult };
import type { ReserveResult } from "../models/ReserveResult";
export type { ReserveResult };
import type { TargetRecord } from "../models/TargetRecord";
export type { TargetRecord };
import { request, type ClientOptions } from "../runtime";

export class LeadsApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async changeLeadStatus(parameters: { targetId: number; leadStatusRequest: LeadStatusRequest }): Promise<LeadStatusResult> {
    const path = "/api/leads/{target_id}/status".replace("{" + "target_id" + "}", encodeURIComponent(String(parameters.targetId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.leadStatusRequest;
    return request(this.options, path, "POST", query, body, headers);
  }
  async listLeads(): Promise<Array<TargetRecord>> {
    const path = "/api/leads";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async reserveLeads(): Promise<ReserveResult> {
    const path = "/api/leads/reserve";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "POST", query, body, headers);
  }
}
