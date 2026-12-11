import type { Browser, BrowserContext, Page } from "playwright";
import { createHash } from "node:crypto";
import type { SourceFunctionTask } from "./function-task.js";
import { localFunctionOrigin } from "./function-task.js";
import type { FunctionDownloadContract } from "./download-types.js";
import type { FunctionFormSession } from "./form-session.js";
import { checkReadableLayout } from "./layout.js";
import { routeMapRequest, type FunctionMapContract } from "./map-frames.js";
import type { CollectionSession } from "./collection-session.js";

export async function functionContext(
  browser: Browser,
  task: SourceFunctionTask,
  width: number,
  errors: string[],
  images: Map<string, string>,
  features: {
    downloads?: FunctionDownloadContract[];
    forms?: FunctionFormSession;
    maps?: FunctionMapContract[];
    collections?: CollectionSession;
    javaScriptEnabled?: boolean;
  } = {},
): Promise<BrowserContext> {
  const { downloads = [], forms, maps = [], collections, javaScriptEnabled = true } = features;
  const context = await browser.newContext({
    ignoreHTTPSErrors: localFunctionOrigin(task.origin),
    viewport: { width, height: 1000 },
    isMobile: width === 390,
    hasTouch: width === 390,
    deviceScaleFactor: 1,
    javaScriptEnabled,
    serviceWorkers: "block",
    acceptDownloads: downloads.length > 0 || Boolean(collections?.exportsEnabled),
  });
  context.setDefaultTimeout(10_000);
  context.setDefaultNavigationTimeout(30_000);
  await context.routeWebSocket("**/*", (route) => route.close());
  await context.route("**/*", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    if (url.origin !== task.origin || url.username || url.password) {
      if (collections && (await collections.intercept(route, errors))) return;
      if (await routeMapRequest(route, task.origin, maps)) return;
      errors.push("FUNCTION_REQUEST_BLOCKED");
      await route.abort("blockedbyclient");
      return;
    }
    try {
      if (forms && (await forms.intercept(route, task))) return;
      if (!["GET", "HEAD"].includes(request.method())) {
        errors.push("FUNCTION_REQUEST_BLOCKED");
        await route.abort("blockedbyclient");
        return;
      }
      const headers: Record<string, string> = { ...request.headers(), authorization: task.authorization };
      for (const name of ["if-none-match", "if-modified-since"]) delete headers[name];
      const response = await route.fetch({ headers, maxRedirects: 0, timeout: 30_000 });
      forms?.observe(url, response);
      if (response.status() >= 300 && response.status() < 400) {
        errors.push("FUNCTION_REDIRECT_BLOCKED");
        await route.abort("blockedbyclient");
      } else {
        if (response.status() === 200 && (response.headers()["content-type"]?.startsWith("image/") || request.resourceType() === "image")) {
          const content = await response.body();
          if (content.byteLength > 20 * 1024 * 1024 || images.size >= 1024) throw new Error("FUNCTION_IMAGE_BOUNDARY");
          images.set(request.url(), createHash("sha256").update(content).digest("hex"));
        }
        await route.fulfill({ response });
      }
    } catch {
      errors.push("FUNCTION_RESOURCE_FAILED");
      await route.abort("failed").catch(() => undefined);
    }
  });
  context.on("page", (page) => {
    page.on("pageerror", () => errors.push("FUNCTION_SCRIPT_ERROR"));
    page.on("response", (response) => {
      if (response.status() >= 400) errors.push("FUNCTION_RESOURCE_FAILED");
    });
    page.on("requestfailed", (request) => {
      const download = downloads.some((entry) => new URL(entry.path, task.origin + "/").href === request.url());
      if (download && request.isNavigationRequest() && request.failure()?.errorText === "net::ERR_ABORTED") return;
      errors.push("FUNCTION_RESOURCE_FAILED");
    });
  });
  return context;
}

export async function inspectFunctionPage(page: Page): Promise<{ layout: "PASSED" | "FAILED"; resources: "PASSED" | "FAILED" }> {
  const checks: { layout: "PASSED" | "FAILED"; resources: "PASSED" | "FAILED" } = { layout: "FAILED", resources: "FAILED" };
  try {
    await page.evaluate(async () => {
      await document.fonts.ready;
      for (let top = 0; top < Math.min(document.documentElement.scrollHeight, 24000); top += innerHeight) {
        scrollTo(0, top);
        await new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve())));
      }
      scrollTo(0, 0);
    });
    await page.waitForFunction(
      () =>
        [...document.images].every((image) => {
          const bounds = image.getBoundingClientRect();
          if (bounds.width <= 0 || bounds.height <= 0) return true;
          for (let current: Element | null = image; current; current = current.parentElement) {
            const style = getComputedStyle(current);
            if (style.display === "none" || style.visibility !== "visible" || Number(style.opacity) === 0) return true;
          }
          return image.complete && image.naturalWidth > 0;
        }),
      null,
      { timeout: 5000 },
    );
    checks.resources = "PASSED";
  } catch {
    checks.resources = "FAILED";
  }
  try {
    await checkReadableLayout(page);
    checks.layout = "PASSED";
  } catch {
    checks.layout = "FAILED";
  }
  return checks;
}

export async function recordInspectionChecks(page: Page, errors: string[], resourceError: string): Promise<void> {
  const checks = await inspectFunctionPage(page);
  if (checks.layout === "FAILED" && !errors.includes("INSPECTION_LAYOUT_FAILED")) errors.push("INSPECTION_LAYOUT_FAILED");
  if (checks.resources === "FAILED") errors.push(resourceError);
}
