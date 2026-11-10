import type { MockBrowserCheck } from "./MockBrowserCheck";
import type { MockScreenshot } from "./MockScreenshot";
export interface MockRunSiteRecord {
  slug: "target-mock-site-01" | "target-mock-site-02";
  stage: string;
  complete: boolean;
  invoice_generated: boolean;
  invoice_delivery: string | null;
  payment: string | null;
  initial_live: boolean;
  updated_live: boolean;
  reset_complete: boolean;
  preview_retired: boolean;
  retirement_source_preserved: boolean | null;
  screenshots: Array<MockScreenshot>;
  browser_checks: Array<MockBrowserCheck>;
}
