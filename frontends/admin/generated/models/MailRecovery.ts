export interface MailRecovery {
  delivery_id: number;
  state: "SENT" | "DRAFT" | "MISSING" | "CHANGED" | "CONTEXT_CHANGED" | "RESUMED";
  can_resume: boolean;
  sender: string;
  recipient: string;
  message_id: string;
  gmail_url: string;
  checked_at: string;
  expires_at: string | null;
  resume_token: string | null;
}
