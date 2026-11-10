import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { TargetPage } from "../models/TargetPage";
export type { TargetPage };
import { request, type ClientOptions } from "../runtime";

export class TargetsApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async listTargets(
    parameters: {
      workflow?: "UNASSIGNED" | "ASSIGNED" | "PROCESSED";
      targetId?: number;
      search?: string;
      freelancerId?: string;
      telephoneStatus?: string;
      invoiceStatus?: string;
      emailApproved?: boolean;
      paid?: boolean;
      live?: boolean;
      sort?:
        | "id"
        | "url"
        | "contact_person"
        | "email"
        | "phone_number"
        | "freelancer_id"
        | "freelancer_username"
        | "telephone_status"
        | "email_approved"
        | "invoice_status"
        | "paid"
        | "live";
      direction?: "asc" | "desc";
      page?: number;
      pageSize?: 10 | 20 | 50;
    } = {},
  ): Promise<TargetPage> {
    const path = "/api/targets";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.workflow !== undefined) query.set("workflow", String(parameters.workflow));
    if (parameters.targetId !== undefined) query.set("target_id", String(parameters.targetId));
    if (parameters.search !== undefined) query.set("search", String(parameters.search));
    if (parameters.freelancerId !== undefined) query.set("freelancer_id", String(parameters.freelancerId));
    if (parameters.telephoneStatus !== undefined) query.set("telephone_status", String(parameters.telephoneStatus));
    if (parameters.invoiceStatus !== undefined) query.set("invoice_status", String(parameters.invoiceStatus));
    if (parameters.emailApproved !== undefined) query.set("email_approved", String(parameters.emailApproved));
    if (parameters.paid !== undefined) query.set("paid", String(parameters.paid));
    if (parameters.live !== undefined) query.set("live", String(parameters.live));
    if (parameters.sort !== undefined) query.set("sort", String(parameters.sort));
    if (parameters.direction !== undefined) query.set("direction", String(parameters.direction));
    if (parameters.page !== undefined) query.set("page", String(parameters.page));
    if (parameters.pageSize !== undefined) query.set("page_size", String(parameters.pageSize));
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
