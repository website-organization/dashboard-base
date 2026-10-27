export interface JobRecord {
  id: number;
  kind: string;
  status: string;
  attempts: number;
  last_error: string | null;
}
