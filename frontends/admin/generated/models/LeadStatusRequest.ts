export interface LeadStatusRequest {
  revision?: number;
  undoable?: boolean;
  status: "DEFERRED" | "NOT_CALLED" | "EMAIL_APPROVED" | "REJECTED" | "UNREACHABLE" | "NOT_SUITABLE";
  consent?: boolean;
}
