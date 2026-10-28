import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { PaymentAssignmentRequest } from "../models/PaymentAssignmentRequest";
export type { PaymentAssignmentRequest };
import type { PaymentPage } from "../models/PaymentPage";
export type { PaymentPage };
import type { PaymentRecord } from "../models/PaymentRecord";
export type { PaymentRecord };
import type { PaymentReviewRecord } from "../models/PaymentReviewRecord";
export type { PaymentReviewRecord };
import { request, type ClientOptions } from "../runtime";

export class PaymentsApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async assignPayment(parameters: { paymentId: number; paymentAssignmentRequest: PaymentAssignmentRequest }): Promise<PaymentRecord> {
    const path = "/api/payments/{payment_id}/assignment".replace("{" + "payment_id" + "}", encodeURIComponent(String(parameters.paymentId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.paymentAssignmentRequest;
    return request(this.options, path, "POST", query, body, headers);
  }
  async listPaymentReviews(parameters: { paymentId: number }): Promise<Array<PaymentReviewRecord>> {
    const path = "/api/payments/{payment_id}/reviews".replace("{" + "payment_id" + "}", encodeURIComponent(String(parameters.paymentId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async listPayments(
    parameters: {
      status?: "UNMATCHED" | "MATCHED" | "REFUND" | "IGNORED";
      needsReview?: boolean;
      page?: number;
      pageSize?: number;
    } = {},
  ): Promise<PaymentPage> {
    const path = "/api/payments";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.status !== undefined) query.set("status", String(parameters.status));
    if (parameters.needsReview !== undefined) query.set("needs_review", String(parameters.needsReview));
    if (parameters.page !== undefined) query.set("page", String(parameters.page));
    if (parameters.pageSize !== undefined) query.set("page_size", String(parameters.pageSize));
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
