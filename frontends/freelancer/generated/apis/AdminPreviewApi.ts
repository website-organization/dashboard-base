import type { AdminPreviewGenerate } from "../models/AdminPreviewGenerate";
export type { AdminPreviewGenerate };
import type { AdminPreviewSettings } from "../models/AdminPreviewSettings";
export type { AdminPreviewSettings };
import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import { request, type ClientOptions } from "../runtime";

export class AdminPreviewApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async generateAdminPreviewPassword(parameters: { adminPreviewGenerate: AdminPreviewGenerate }): Promise<AdminPreviewSettings> {
    const path = "/api/admin/preview-password";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.adminPreviewGenerate;
    return request(this.options, path, "POST", query, body, headers);
  }
  async getAdminPreviewPassword(): Promise<AdminPreviewSettings> {
    const path = "/api/admin/preview-password";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
