export interface JobAdminChangeMediaGoal {
  id: string;
  title: string;
  prompt: string;
  source: string | null;
  target: string;
  format: "PNG" | "JPEG" | "WEBP";
  aspect_ratio: string;
  acceptance: Array<string>;
}
