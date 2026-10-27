export interface UserSession {
  id: number;
  username: string;
  role: "ADMIN" | "FREELANCER";
  csrf_token: string;
}
