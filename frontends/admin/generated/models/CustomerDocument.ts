export interface CustomerDocument {
  kind: "OFFER" | "INVOICE";
  filename: string;
  sent_at: string;
  sha256: string;
  url: string;
}
