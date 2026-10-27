import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { CustomerOffer } from "../models/CustomerOffer";
export type { CustomerOffer };
import type { CustomerOrderRequest } from "../models/CustomerOrderRequest";
export type { CustomerOrderRequest };
import { request, type ClientOptions } from "../runtime";

export class CustomersApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async confirmCustomerOrder(parameters: { customerId: string; customerOrderRequest: CustomerOrderRequest }): Promise<CustomerOffer> {
    const path = "/api/customers/{customer_id}/orders".replace("{" + "customer_id" + "}", encodeURIComponent(String(parameters.customerId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.customerOrderRequest;
    return request(this.options, path, "POST", query, body, headers);
  }
  async getCustomerOffer(parameters: { customerId: string }): Promise<CustomerOffer> {
    const path = "/api/customers/{customer_id}".replace("{" + "customer_id" + "}", encodeURIComponent(String(parameters.customerId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
