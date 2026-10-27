import type { BillingDetails } from "./BillingDetails";
export interface CustomerOrderRequest {
  confirmation_token: string;
  confirmed: boolean;
  billing: BillingDetails;
}
