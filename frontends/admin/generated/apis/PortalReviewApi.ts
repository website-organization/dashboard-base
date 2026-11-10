import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import { request, type ClientOptions } from "../runtime";

export class PortalReviewApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async approveAdminPreviewReview(parameters: {
    code: string;
    csrfToken: string;
    buildId: string;
    commit: string;
    sequence: string;
    confirmed: string;
    desktopNavigation: string;
    desktopLayout: string;
    desktopMedia: string;
    desktopFunctions: string;
    mobileNavigation: string;
    mobileLayout: string;
    mobileMedia: string;
    mobileFunctions: string;
  }): Promise<ApiProblem> {
    const path = "/portal/review/{code}/approve".replace("{" + "code" + "}", encodeURIComponent(String(parameters.code)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const form = new FormData();
    form.set("csrf_token", parameters.csrfToken);
    form.set("build_id", parameters.buildId);
    form.set("commit", parameters.commit);
    form.set("sequence", parameters.sequence);
    form.set("confirmed", parameters.confirmed);
    form.set("desktop_navigation", parameters.desktopNavigation);
    form.set("desktop_layout", parameters.desktopLayout);
    form.set("desktop_media", parameters.desktopMedia);
    form.set("desktop_functions", parameters.desktopFunctions);
    form.set("mobile_navigation", parameters.mobileNavigation);
    form.set("mobile_layout", parameters.mobileLayout);
    form.set("mobile_media", parameters.mobileMedia);
    form.set("mobile_functions", parameters.mobileFunctions);
    const body = form;
    return request(this.options, path, "POST", query, body, headers);
  }
  async launchAdminPreviewReview(parameters: { code: string }): Promise<ApiProblem> {
    const path = "/portal/review/{code}/preview".replace("{" + "code" + "}", encodeURIComponent(String(parameters.code)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async loginAdminPreviewReview(parameters: { code: string; username: string; password: string; csrfToken: string }): Promise<ApiProblem> {
    const path = "/portal/review/{code}/login".replace("{" + "code" + "}", encodeURIComponent(String(parameters.code)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const form = new FormData();
    form.set("username", parameters.username);
    form.set("password", parameters.password);
    form.set("csrf_token", parameters.csrfToken);
    const body = form;
    return request(this.options, path, "POST", query, body, headers);
  }
  async showAdminPreviewReview(parameters: { code: string }): Promise<string> {
    const path = "/portal/review/{code}".replace("{" + "code" + "}", encodeURIComponent(String(parameters.code)));
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
