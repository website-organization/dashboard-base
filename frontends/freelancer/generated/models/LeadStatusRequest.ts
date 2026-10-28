export interface LeadStatusRequest {
  revision?: number;
  undoable?: boolean;
  status: "NOT_CALLED" | "EMAIL_APPROVED" | "REJECTED" | "UNREACHABLE" | "NOT_SUITABLE";
  consent?: boolean;
  media_consent?: string;
}
