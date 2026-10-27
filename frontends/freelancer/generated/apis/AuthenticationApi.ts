import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import type { LoginRequest } from "../models/LoginRequest";
export type { LoginRequest };
import type { UserSession } from "../models/UserSession";
export type { UserSession };
import { request, type ClientOptions } from "../runtime";

export class AuthenticationApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async getSession(): Promise<UserSession> {
    const path = "/api/session";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
  async login(parameters: { loginRequest: LoginRequest }): Promise<UserSession> {
    const path = "/api/login";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = parameters.loginRequest;
    return request(this.options, path, "POST", query, body, headers);
  }
  async logout(): Promise<void> {
    const path = "/api/logout";
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    const body = undefined;
    return request(this.options, path, "POST", query, body, headers);
  }
}
