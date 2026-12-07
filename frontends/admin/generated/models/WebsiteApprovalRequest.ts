export interface WebsiteApprovalRequest {
  build_id: number;
  commit: string;
  sequence: number;
  confirmed: boolean;
}
