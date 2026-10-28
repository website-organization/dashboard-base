export interface CustomerDomainRequest {
  hostname: string;
  version: number;
  confirmed: boolean;
  confirmation_token: string;
}
