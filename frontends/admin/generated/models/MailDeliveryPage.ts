import type { MailDeliveryRecord } from "./MailDeliveryRecord";
export interface MailDeliveryPage {
  items: Array<MailDeliveryRecord>;
  total: number;
}
