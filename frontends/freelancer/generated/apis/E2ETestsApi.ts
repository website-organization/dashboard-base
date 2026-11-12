import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { E2ECatalog } from "../models/E2ECatalog";
export type { E2ECatalog };
import type { E2EHistory } from "../models/E2EHistory";
export type { E2EHistory };
import type { E2ERunDetail } from "../models/E2ERunDetail";
export type { E2ERunDetail };
import type { E2ESelectionRequest } from "../models/E2ESelectionRequest";
export type { E2ESelectionRequest };
import type { E2ESequence } from "../models/E2ESequence";
export type { E2ESequence };
import type { E2ESequencePage } from "../models/E2ESequencePage";
export type { E2ESequencePage };
import type { TestCancellationRequest } from "../models/TestCancellationRequest";
export type { TestCancellationRequest };
import { request, type ClientOptions } from "../runtime";

export class E2ETestsApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async cancelE2ESelection(parameters: { identifier: number; testCancellationRequest: TestCancellationRequest }): Promise<E2ESequence> {
    const path = "/api/e2e-tests/sequences/{identifier}/cancel".replace("{" + "identifier" + "}", encodeURIComponent(String(parameters.identifier)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.testCancellationRequest;
    return request(this.options, path, "POST", query, body, headers);
  }
  async getE2ECatalog(): Promise<E2ECatalog> {
    const path = "/api/e2e-tests/catalog";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async getE2EHistory(
    parameters: {
      scenario?: "ALL" | "website-flow" | "lead-flow" | "website-preview-flow" | "website-update-flow";
      status?: "ALL" | "QUEUED" | "RUNNING" | "RESETTING" | "CANCELLING" | "PASSED" | "FAILED" | "CANCELLED";
      fromDate?: string;
      toDate?: string;
      page?: number;
      pageSize?: 10 | 20 | 50;
    } = {},
  ): Promise<E2EHistory> {
    const path = "/api/e2e-tests";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.scenario !== undefined) query.set("scenario", String(parameters.scenario));
    if (parameters.status !== undefined) query.set("status", String(parameters.status));
    if (parameters.fromDate !== undefined) query.set("from_date", String(parameters.fromDate));
    if (parameters.toDate !== undefined) query.set("to_date", String(parameters.toDate));
    if (parameters.page !== undefined) query.set("page", String(parameters.page));
    if (parameters.pageSize !== undefined) query.set("page_size", String(parameters.pageSize));
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async getE2ERun(parameters: { identifier: string }): Promise<E2ERunDetail> {
    const path = "/api/e2e-tests/runs/{identifier}".replace("{" + "identifier" + "}", encodeURIComponent(String(parameters.identifier)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async getE2ESequence(parameters: { identifier: number }): Promise<E2ESequence> {
    const path = "/api/e2e-tests/sequences/{identifier}".replace("{" + "identifier" + "}", encodeURIComponent(String(parameters.identifier)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async getE2ESequences(
    parameters: {
      page?: number;
      pageSize?: 10 | 20 | 50;
    } = {},
  ): Promise<E2ESequencePage> {
    const path = "/api/e2e-tests/sequences";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.page !== undefined) query.set("page", String(parameters.page));
    if (parameters.pageSize !== undefined) query.set("page_size", String(parameters.pageSize));
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async startE2ESelection(parameters: { e2ESelectionRequest: E2ESelectionRequest }): Promise<E2ESequence> {
    const path = "/api/e2e-tests/sequences";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.e2ESelectionRequest;
    return request(this.options, path, "POST", query, body, headers);
  }
}
