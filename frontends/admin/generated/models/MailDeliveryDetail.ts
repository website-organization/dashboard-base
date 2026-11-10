import type { MailDeliveryDetailAttachmentsInner } from "./MailDeliveryDetailAttachmentsInner";
import type { MailDeliveryRecord } from "./MailDeliveryRecord";
export interface MailDeliveryDetail {
  delivery: MailDeliveryRecord;
  sender: string;
  subject: string;
  text: string;
  attachments: Array<MailDeliveryDetailAttachmentsInner>;
}
