export interface FunctionFormOption {
  value: string;
  selected: boolean;
  disabled: boolean;
  label: string;
}

export interface FunctionFormField {
  name: string;
  type: string;
  required: boolean;
  disabled: boolean;
  value?: string;
  checked?: boolean;
  multiple?: boolean;
  options?: FunctionFormOption[];
  min?: string;
  max?: string;
  step?: string;
  pattern?: string;
  minlength?: string;
  maxlength?: string;
  accept?: string;
  size?: string;
}

export interface FunctionFormContract {
  id: string;
  case_id: string;
  build_id: number;
  backend_version: number;
  source_sha256: string;
  path: string;
  key: string;
  fields: FunctionFormField[];
  language: string;
  receipt_text: string;
  contract_sha256: string;
}

export interface FunctionFormSubmission {
  receipt: string;
  fields: Record<string, string>;
}

export interface FunctionFormProof extends FunctionFormSubmission {
  id: string;
  case_id: string;
  contract_sha256: string;
}
