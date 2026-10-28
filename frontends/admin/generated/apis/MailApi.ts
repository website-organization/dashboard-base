import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { MailDeliveryPage } from "../models/MailDeliveryPage";
export type { MailDeliveryPage };
import { request, type ClientOptions } from "../runtime";

export class MailApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async listMailDeliveries(
    parameters: {
      page?: number;
      pageSize?: number;
      status?: "PREPARED" | "SENDING" | "UNCERTAIN" | "SENT";
    } = {},
  ): Promise<MailDeliveryPage> {
    const path = "/api/mail-deliveries";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.page !== undefined) query.set("page", String(parameters.page));
    if (parameters.pageSize !== undefined) query.set("page_size", String(parameters.pageSize));
    if (parameters.status !== undefined) query.set("status", String(parameters.status));
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
