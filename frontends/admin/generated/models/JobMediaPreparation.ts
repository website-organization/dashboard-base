import type { JobMediaVariant } from "./JobMediaVariant";
export interface JobMediaPreparation {
  id: string;
  label: string;
  status: string;
  instruction: string;
  original_url: string;
  original_path: string;
  started_at?: string | null;
  finished_at?: string | null;
  prompt: string;
  output?: string | null;
  error?: string | null;
  approved_variant?: string | null;
  variants: Array<JobMediaVariant>;
}
