export interface HostingOverview {
  state: "AVAILABLE" | "PREPARE" | "EXHAUSTED" | "UNKNOWN" | "FAULT" | "BUSY" | "CLOSED";
  message: string;
  production_servers: number;
  accepting_servers: number;
  recovered: boolean;
  policy: { [key: string]: number };
}
