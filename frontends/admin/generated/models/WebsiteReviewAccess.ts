export interface WebsiteReviewAccess {
  slug: string;
  url: string;
  username: "review";
  password: string;
  expires_at: Date;
  commit: string;
  published_at: Date;
}
