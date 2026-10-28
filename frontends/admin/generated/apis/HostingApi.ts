import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { HostingServerList } from "../models/HostingServerList";
export type { HostingServerList };
import type { HostingServerRecord } from "../models/HostingServerRecord";
export type { HostingServerRecord };
import type { HostingServerRequest } from "../models/HostingServerRequest";
export type { HostingServerRequest };
import type { HostingServerUpdateRequest } from "../models/HostingServerUpdateRequest";
export type { HostingServerUpdateRequest };
import { request, type ClientOptions } from "../runtime";

export class HostingApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async createHostingServer(parameters: { hostingServerRequest: HostingServerRequest }): Promise<HostingServerRecord> {
    const path = "/api/hosting-servers";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.hostingServerRequest;
    return request(this.options, path, "POST", query, body, headers);
  }
  async listHostingServers(): Promise<HostingServerList> {
    const path = "/api/hosting-servers";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async refreshHostingMeasurements(): Promise<HostingServerList> {
    const path = "/api/hosting-servers/refresh";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "POST", query, body, headers);
  }
  async updateHostingServer(parameters: { serverId: string; hostingServerUpdateRequest: HostingServerUpdateRequest }): Promise<HostingServerRecord> {
    const path = "/api/hosting-servers/{server_id}".replace("{" + "server_id" + "}", encodeURIComponent(String(parameters.serverId)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.hostingServerUpdateRequest;
    return request(this.options, path, "PUT", query, body, headers);
  }
}
