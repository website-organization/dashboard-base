export interface AdminTestRunRequest {
  suite: "unit" | "lead-flow";
  request_key: string;
  test_ids: Array<string>;
  confirmed: boolean;
}
