import type { AdminCustomer } from "./AdminCustomer";
export interface AdminCustomerPage {
  counts: { [key: string]: number };
  items: Array<AdminCustomer>;
  total: number;
}
