export interface InteractiveTestEvent {
  event: string;
  at: string;
  stage?: string;
  next_stage?: string;
  actor_id?: number;
  branch_index?: number;
  error?: string;
}
