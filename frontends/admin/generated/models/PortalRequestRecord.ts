import type { PortalUploadRecord } from "./PortalUploadRecord";
export interface PortalRequestRecord {
  id: number;
  prompt: string;
  status: "PENDING" | "BUILDING" | "PUSHED" | "UNCHANGED" | "FAILED" | "WAITING_REPLY" | "ANSWERED";
  question: string | null;
  created_at: string;
  reply_to_id: number | null;
  uploads: Array<PortalUploadRecord>;
}
