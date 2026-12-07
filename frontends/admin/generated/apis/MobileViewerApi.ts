import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { MobileViewerRequest } from "../models/MobileViewerRequest";
export type { MobileViewerRequest };
import type { MobileViewerResult } from "../models/MobileViewerResult";
export type { MobileViewerResult };
import { request, type ClientOptions } from "../runtime";

export class MobileViewerApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async enterMobileViewer(parameters: { ticket: string }): Promise<ApiProblem> {
    const path = "/portal/mobile/enter";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.ticket !== undefined) query.set("ticket", String(parameters.ticket));
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async mobileBrowserFrames(parameters: { scope: string; kind: string; tab: string; generation: string }): Promise<void> {
    const path = "/portal/mobile/{scope}/{kind}/frames/{tab}/{generation}"
      .replace("{" + "scope" + "}", encodeURIComponent(String(parameters.scope)))
      .replace("{" + "kind" + "}", encodeURIComponent(String(parameters.kind)))
      .replace("{" + "tab" + "}", encodeURIComponent(String(parameters.tab)))
      .replace("{" + "generation" + "}", encodeURIComponent(String(parameters.generation)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async showMobileViewer(parameters: { scope: string; kind: "original" | "published" | "working" }): Promise<void> {
    const path = "/portal/mobile/{scope}/{kind}"
      .replace("{" + "scope" + "}", encodeURIComponent(String(parameters.scope)))
      .replace("{" + "kind" + "}", encodeURIComponent(String(parameters.kind)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async updateMobileSession(parameters: { mobileViewerRequest: MobileViewerRequest }): Promise<MobileViewerResult> {
    const path = "/portal/mobile/session";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.mobileViewerRequest;
    return request(this.options, path, "POST", query, body, headers);
  }
}
