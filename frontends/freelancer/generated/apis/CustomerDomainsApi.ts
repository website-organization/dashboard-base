import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { CustomerDomain } from "../models/CustomerDomain";
export type { CustomerDomain };
import type { CustomerDomainCheckRequest } from "../models/CustomerDomainCheckRequest";
export type { CustomerDomainCheckRequest };
import type { CustomerDomainRequest } from "../models/CustomerDomainRequest";
export type { CustomerDomainRequest };
import { request, type ClientOptions } from "../runtime";

export class CustomerDomainsApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async checkCustomerDomain(parameters: { customerId: string; customerDomainCheckRequest: CustomerDomainCheckRequest }): Promise<CustomerDomain> {
    const path = "/api/customers/{customer_id}/domain/check".replace("{" + "customer_id" + "}", encodeURIComponent(String(parameters.customerId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.customerDomainCheckRequest;
    return request(this.options, path, "POST", query, body, headers);
  }
  async configureCustomerDomain(parameters: { customerId: string; customerDomainRequest: CustomerDomainRequest }): Promise<CustomerDomain> {
    const path = "/api/customers/{customer_id}/domain".replace("{" + "customer_id" + "}", encodeURIComponent(String(parameters.customerId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.customerDomainRequest;
    return request(this.options, path, "POST", query, body, headers);
  }
  async getCustomerDomain(parameters: { customerId: string }): Promise<CustomerDomain> {
    const path = "/api/customers/{customer_id}/domain".replace("{" + "customer_id" + "}", encodeURIComponent(String(parameters.customerId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
