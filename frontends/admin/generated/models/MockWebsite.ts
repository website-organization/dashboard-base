export interface MockWebsite {
  slug: string;
  name: string;
  original_url: string;
  live_hostname: string;
  target_id: number;
  freelancer_id: number | null;
  freelancer_username: string | null;
}
