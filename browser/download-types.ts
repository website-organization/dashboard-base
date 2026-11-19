export interface FunctionDownloadContract {
  id: string;
  case_id: string;
  source_url: string;
  path: string;
  sha256: string;
  bytes: number;
  filename: string;
  contract_sha256: string;
}

export interface FunctionDownloadProof {
  id: string;
  case_id: string;
  contract_sha256: string;
  file: string;
  sha256: string;
  bytes: number;
  filename: string;
}
