import type { ApiProblem } from "../models/ApiProblem";
export type { ApiProblem };
import { request, type ClientOptions } from "../runtime";

export class HostingAuthorizationApi {
  constructor(private readonly options: ClientOptions = {}) {}
  async authorizeHostingReservation(parameters: { reservationId: number; proof: string; recordSha256: string }): Promise<void> {
    const path = "/api/hosting-reservations/{reservation_id}/authorize".replace(
      "{" + "reservation_id" + "}",
      encodeURIComponent(String(parameters.reservationId)),
    );
    const query = new URLSearchParams();
    const headers: Record<string, string> = {};
    if (parameters.proof !== undefined) query.set("proof", String(parameters.proof));
    if (parameters.recordSha256 !== undefined) query.set("record_sha256", String(parameters.recordSha256));
    const body = undefined;
    return request(this.options, path, "GET", query, body, headers);
  }
}
