export interface JobWebsitePlanFunction {
  id: string;
  kind: string;
  original: string;
  planned: boolean;
  section_id: string | null;
  implementation: string | null;
  interaction: string | null;
  states: Array<string>;
}
