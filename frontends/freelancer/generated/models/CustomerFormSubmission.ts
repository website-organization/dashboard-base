import type { CustomerFormField } from "./CustomerFormField";
export interface CustomerFormSubmission {
  recipient: string;
  reply_to?: string | null;
  fields: Array<CustomerFormField>;
}
