import { join } from "node:path";
import { createHash } from "node:crypto";
import { catalogBody } from "./original-catalog-payload.js";
import type { BrowserContext } from "playwright";
import { originalFile, originalFileLimit } from "./original-task.js";
import type { OriginalAuditPayload, OriginalAuditView, OriginalResource } from "./original-types.js";

export async function originalNetwork(
  context: BrowserContext,
  payload: OriginalAuditPayload,
  resources: OriginalResource[],
  directory: string,
  owner: number,
  requests: OriginalAuditView["requests"],
): Promise<void> {
  await context.routeWebSocket("**/*", (route) => route.close());
  await context.route("**/*", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    url.hash = "";
    const observed: OriginalAuditView["requests"][number] = {
      url: url.href,
      method: request.method(),
      resource_type: request.resourceType(),
      status: "BLOCKED",
      sha256: null,
    };
    if (requests.length >= 4096) {
      await route.abort("blockedbyclient");
      return;
    }
    requests.push(observed);
    const catalog =
      request.method() === "POST" && request.resourceType() === "xhr"
        ? payload.catalogs?.find((target) => target.url === url.href && catalogBody(target) === request.postData())
        : undefined;
    if ((!["GET", "HEAD"].includes(request.method()) && !catalog) || !["http:", "https:"].includes(url.protocol) || url.username || url.password) {
      await route.abort("blockedbyclient");
      return;
    }
    let candidates = resources.filter((entry) => new URL(entry.url).href === url.href || new URL(entry.final_url).href === url.href);
    if (catalog) {
      candidates = candidates.filter((entry) => entry.sha256 === catalog.response_sha256);
      observed.request_body_sha256 = createHash("sha256").update(catalogBody(catalog)).digest("hex");
    }
    if (request.isNavigationRequest() && new URL(payload.url).href === url.href) {
      const aliases = new Set([payload.url, ...payload.aliases].map((address) => new URL(address).href));
      candidates = resources.filter(
        (entry) => entry.sha256 === payload.document_sha256 && (aliases.has(new URL(entry.url).href) || aliases.has(new URL(entry.final_url).href)),
      );
    }
    const variants = new Set(candidates.map((entry) => `${entry.sha256}:${entry.content_type}`));
    if (variants.size !== 1) {
      observed.status = candidates.length ? "AMBIGUOUS" : "MISSING";
      await route.abort("blockedbyclient");
      return;
    }
    const entry = candidates[0];
    if (!entry) throw new Error("ORIGINAL_RESPONSE_MISSING");
    try {
      const limit = originalFileLimit(entry.url, entry.sha256, payload.models);
      const content = await originalFile(join(directory, entry.sha256 + ".body"), owner, limit, entry.sha256);
      if (content.byteLength !== entry.size) throw new Error("ORIGINAL_RESPONSE_SIZE");
      await route.fulfill({ status: 200, contentType: entry.content_type, body: request.method() === "HEAD" ? Buffer.alloc(0) : content });
      observed.status = "ARCHIVED";
      observed.sha256 = entry.sha256;
    } catch {
      observed.status = "BLOCKED";
      await route.abort("blockedbyclient").catch(() => undefined);
    }
  });
}
