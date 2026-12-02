import type { Browser, BrowserContext } from "playwright";
import type { IterationTask } from "./iteration-protocol.js";
import { localFunctionOrigin } from "./function-task.js";
import type { FunctionFormSession } from "./form-session.js";

export async function iterationContext(
  browser: Browser,
  task: IterationTask,
  width: number,
  errors: string[],
  downloadPaths: string[] = [],
  forms?: FunctionFormSession,
): Promise<BrowserContext> {
  const local = localFunctionOrigin(task.origin);
  const context = await browser.newContext({
    viewport: { width, height: 1000 },
    ignoreHTTPSErrors: local,
    isMobile: width === 390,
    hasTouch: width === 390,
    deviceScaleFactor: 1,
    serviceWorkers: "block",
    acceptDownloads: downloadPaths.length > 0,
    extraHTTPHeaders: { authorization: task.authorization },
  });
  await context.addCookies([
    {
      name: "iteration_inspection",
      value: task.authorization.slice("Inspection ".length),
      url: task.origin + "/",
      httpOnly: true,
      secure: new URL(task.origin).protocol === "https:",
      sameSite: "Strict",
      expires: Date.parse(task.expires_at) / 1000,
    },
  ]);
  if (local) await context.grantPermissions(["local-network-access"], { origin: task.origin });
  context.setDefaultTimeout(10_000);
  context.setDefaultNavigationTimeout(30_000);
  await context.routeWebSocket(
    (url) => url.origin.replace(/^ws(s?):/, "http$1:") !== task.origin || url.pathname !== "/__vite_hmr",
    (route) => route.close(),
  );
  await context.route("**/*", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    if (url.origin !== task.origin || url.username || url.password) {
      errors.push("INSPECTION_REQUEST_BLOCKED");
      await route.abort("blockedbyclient");
      return;
    }
    try {
      if (forms && (await forms.intercept(route, task))) return;
      if (!["GET", "HEAD"].includes(request.method())) {
        errors.push("INSPECTION_REQUEST_BLOCKED");
        await route.abort("blockedbyclient");
        return;
      }
      const headers = { ...request.headers(), authorization: task.authorization };
      const response = await route.fetch({ headers, maxRedirects: 0, timeout: 30_000 });
      forms?.observe(url, response);
      if (response.status() >= 300 && response.status() < 400) {
        errors.push("INSPECTION_REDIRECT_BLOCKED");
        await route.abort("blockedbyclient");
      } else await route.fulfill({ response });
    } catch {
      errors.push("INSPECTION_RESOURCE_FAILED");
      await route.abort("failed").catch(() => undefined);
    }
  });
  context.on("page", (page) => {
    page.on("pageerror", () => errors.push("INSPECTION_SCRIPT_ERROR"));
    page.on("response", (response) => {
      if (response.status() >= 400) errors.push("INSPECTION_RESOURCE_FAILED");
    });
    page.on("requestfailed", (request) => {
      const download = downloadPaths.some((path) => new URL(path, task.origin + "/").href === request.url());
      if (download && request.isNavigationRequest() && request.failure()?.errorText === "net::ERR_ABORTED") return;
      errors.push("INSPECTION_RESOURCE_FAILED");
    });
  });
  return context;
}
