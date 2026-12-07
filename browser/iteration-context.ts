import type { Browser, BrowserContext } from "playwright";
import type { IterationTask } from "./iteration-protocol.js";
import { canceledGoogleMapRequest, routeGoogleMapRequest } from "./google-map-requests.js";
import { localFunctionOrigin } from "./function-task.js";
import type { FunctionFormSession } from "./form-session.js";
import { inspectionDiagnostic, type InspectionDiagnostic } from "./inspection-diagnostics.js";
import { trackInspectionNavigation } from "./inspection-navigation.js";

export async function iterationContext(
  browser: Browser,
  task: IterationTask,
  width: number,
  errors: string[],
  downloadPaths: string[] = [],
  forms?: FunctionFormSession,
  diagnostics: InspectionDiagnostic[] = [],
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
    if (await routeGoogleMapRequest(route, task.origin)) return;
    const request = route.request();
    const url = new URL(request.url());
    if (url.origin !== task.origin || url.username || url.password) {
      errors.push("INSPECTION_REQUEST_BLOCKED");
      inspectionDiagnostic(diagnostics, { code: "INSPECTION_REQUEST_BLOCKED", url: request.url(), message: "Anfrage außerhalb des Prüfbereichs" });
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
    } catch (error) {
      errors.push("INSPECTION_RESOURCE_FAILED");
      inspectionDiagnostic(diagnostics, {
        code: "INSPECTION_RESOURCE_FAILED",
        url: request.url(),
        message: error instanceof Error ? error.message : String(error),
      });
      await route.abort("failed").catch(() => undefined);
    }
  });
  context.on("page", (page) => {
    trackInspectionNavigation(page);
    page.on("pageerror", (error) => {
      errors.push("INSPECTION_SCRIPT_ERROR");
      inspectionDiagnostic(diagnostics, { code: "INSPECTION_SCRIPT_ERROR", url: page.url(), message: error.message });
    });
    page.on("response", (response) => {
      if (response.status() >= 400) {
        errors.push("INSPECTION_RESOURCE_FAILED");
        inspectionDiagnostic(diagnostics, {
          code: "INSPECTION_RESOURCE_FAILED",
          url: response.url(),
          status: response.status(),
          message: response.statusText(),
        });
      }
    });
    page.on("requestfailed", (request) => {
      const download = downloadPaths.some((path) => new URL(path, task.origin + "/").href === request.url());
      if (download && request.isNavigationRequest() && request.failure()?.errorText === "net::ERR_ABORTED") return;
      if (canceledGoogleMapRequest(request, task.origin)) {
        inspectionDiagnostic(diagnostics, {
          code: "INSPECTION_GOOGLE_REQUEST_CANCELED",
          url: request.url(),
          message: "Zugelassene Google-Kartenanfrage abgebrochen; die aktuelle Darstellung wird unabhängig davon geprüft",
        });
        return;
      }
      errors.push("INSPECTION_RESOURCE_FAILED");
      inspectionDiagnostic(diagnostics, {
        code: "INSPECTION_RESOURCE_FAILED",
        url: request.url(),
        message: request.failure()?.errorText ?? "Unbekannter Netzwerkfehler",
      });
    });
  });
  return context;
}
