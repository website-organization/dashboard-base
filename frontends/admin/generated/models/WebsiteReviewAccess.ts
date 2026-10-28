export interface WebsiteReviewAccess {
  slug: string;
  url: string;
  username: "review";
  password: string;
  expires_at: string;
  commit: string;
  published_at: string;
}
