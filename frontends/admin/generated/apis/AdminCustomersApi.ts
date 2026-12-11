import type { AdminCustomer } from "../models/AdminCustomer";
export type { AdminCustomer };
import type { AdminCustomerPage } from "../models/AdminCustomerPage";
export type { AdminCustomerPage };
import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { CreateCustomerDemo202Response } from "../models/CreateCustomerDemo202Response";
export type { CreateCustomerDemo202Response };
import type { WebsiteApproval } from "../models/WebsiteApproval";
export type { WebsiteApproval };
import type { WebsiteApprovalRequest } from "../models/WebsiteApprovalRequest";
export type { WebsiteApprovalRequest };
import { request, type ClientOptions } from "../runtime";

export class AdminCustomersApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async approvePaidCustomer(parameters: { customerId: string; websiteApprovalRequest: WebsiteApprovalRequest }): Promise<WebsiteApproval> {
    const path = "/api/admin/customers/{customer_id}/approval".replace("{" + "customer_id" + "}", encodeURIComponent(String(parameters.customerId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.websiteApprovalRequest;
    return request(this.options, path, "POST", query, body, headers);
  }
  async createCustomerDemo(parameters: { customerId: string; body: object }): Promise<CreateCustomerDemo202Response> {
    const path = "/api/admin/customers/{customer_id}/demo".replace("{" + "customer_id" + "}", encodeURIComponent(String(parameters.customerId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.body;
    return request(this.options, path, "POST", query, body, headers);
  }
  async deleteAdminCustomer(parameters: { customerId: string }): Promise<void> {
    const path = "/api/admin/customers/{customer_id}".replace("{" + "customer_id" + "}", encodeURIComponent(String(parameters.customerId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "DELETE", query, body, headers);
  }
  async downloadSentCustomerDocument(parameters: { customerId: string; deliveryId: number; partId: number }): Promise<Blob> {
    const path = "/api/admin/customers/{customer_id}/documents/{delivery_id}/{part_id}"
      .replace("{" + "customer_id" + "}", encodeURIComponent(String(parameters.customerId)))
      .replace("{" + "delivery_id" + "}", encodeURIComponent(String(parameters.deliveryId)))
      .replace("{" + "part_id" + "}", encodeURIComponent(String(parameters.partId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async getAdminCustomer(parameters: { customerId: string }): Promise<AdminCustomer> {
    const path = "/api/admin/customers/{customer_id}".replace("{" + "customer_id" + "}", encodeURIComponent(String(parameters.customerId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async listAdminCustomers(
    parameters: {
      search?: string;
      category?:
        | "DEMO_NOT_STARTED"
        | "DEMO_PREPARING"
        | "DEMO_UPDATING"
        | "DEMO_REVIEW"
        | "MAIL_SENT"
        | "INVOICE_REQUESTED"
        | "PAID_DNS_PENDING"
        | "LIVE_PREPARING"
        | "LIVE";
      page?: number;
      pageSize?: 10 | 20 | 50;
    } = {},
  ): Promise<AdminCustomerPage> {
    const path = "/api/admin/customers";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.search !== undefined) query.set("search", String(parameters.search));
    if (parameters.category !== undefined) query.set("category", String(parameters.category));
    if (parameters.page !== undefined) query.set("page", String(parameters.page));
    if (parameters.pageSize !== undefined) query.set("page_size", String(parameters.pageSize));
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
