export interface StartInteractiveTestRequest {
  mode: "INTERACTIVE" | "AUTOMATIC";
  request_key: string;
  confirmed: boolean;
}
