import type { PaymentRecord } from "./PaymentRecord";
export interface PaymentPage {
  items: Array<PaymentRecord>;
  total: number;
}
