import type { MockWebsite } from "./MockWebsite";
export interface MockWebsiteCatalog {
  configured: boolean;
  sites: Array<MockWebsite>;
}
