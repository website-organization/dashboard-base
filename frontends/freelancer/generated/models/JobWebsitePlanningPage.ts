import type { JobWebsiteMappedElement } from "./JobWebsiteMappedElement";
import type { JobWebsitePlanFunction } from "./JobWebsitePlanFunction";
import type { JobWebsitePlanSection } from "./JobWebsitePlanSection";
export interface JobWebsitePlanningPage {
  id: string;
  title: string;
  path: string | null;
  purpose: string;
  status: string;
  elements: Array<JobWebsiteMappedElement>;
  functions: Array<JobWebsitePlanFunction>;
  sections: Array<JobWebsitePlanSection>;
  details: Array<string>;
}
