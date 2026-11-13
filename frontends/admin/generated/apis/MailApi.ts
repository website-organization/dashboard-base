import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { MailDeliveryDetail } from "../models/MailDeliveryDetail";
export type { MailDeliveryDetail };
import type { MailDeliveryPage } from "../models/MailDeliveryPage";
export type { MailDeliveryPage };
import type { MailRecovery } from "../models/MailRecovery";
export type { MailRecovery };
import type { MailResumeRequest } from "../models/MailResumeRequest";
export type { MailResumeRequest };
import { request, type ClientOptions } from "../runtime";

export class MailApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async checkMailDelivery(parameters: { deliveryId: number; body: object }): Promise<MailRecovery> {
    const path = "/api/mail-deliveries/{delivery_id}/check".replace("{" + "delivery_id" + "}", encodeURIComponent(String(parameters.deliveryId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.body;
    return request(this.options, path, "POST", query, body, headers);
  }
  async getMailDelivery(parameters: { deliveryId: number }): Promise<MailDeliveryDetail> {
    const path = "/api/mail-deliveries/{delivery_id}".replace("{" + "delivery_id" + "}", encodeURIComponent(String(parameters.deliveryId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async listMailDeliveries(
    parameters: {
      customerId?: string;
      page?: number;
      pageSize?: number;
      status?: "PREPARED" | "SENDING" | "UNCERTAIN" | "SENT";
    } = {},
  ): Promise<MailDeliveryPage> {
    const path = "/api/mail-deliveries";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.customerId !== undefined) query.set("customer_id", String(parameters.customerId));
    if (parameters.page !== undefined) query.set("page", String(parameters.page));
    if (parameters.pageSize !== undefined) query.set("page_size", String(parameters.pageSize));
    if (parameters.status !== undefined) query.set("status", String(parameters.status));
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async resumeMailDelivery(parameters: { deliveryId: number; mailResumeRequest: MailResumeRequest }): Promise<MailRecovery> {
    const path = "/api/mail-deliveries/{delivery_id}/resume".replace("{" + "delivery_id" + "}", encodeURIComponent(String(parameters.deliveryId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.mailResumeRequest;
    return request(this.options, path, "POST", query, body, headers);
  }
  async viewMailAttachment(parameters: { deliveryId: number; partId: number }): Promise<Blob> {
    const path = "/api/mail-deliveries/{delivery_id}/attachments/{part_id}"
      .replace("{" + "delivery_id" + "}", encodeURIComponent(String(parameters.deliveryId)))
      .replace("{" + "part_id" + "}", encodeURIComponent(String(parameters.partId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
