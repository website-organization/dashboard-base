export interface E2ESelectionRequest {
  request_key: string;
  test_ids: Set<string>;
  confirmed: boolean;
}
