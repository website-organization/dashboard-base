import type { MockRunRecord } from "./MockRunRecord";
export interface MockRunStatus {
  runtime_ready: boolean;
  runs: Array<MockRunRecord>;
}
