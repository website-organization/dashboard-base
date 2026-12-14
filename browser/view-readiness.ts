import { setTimeout as pause } from "node:timers/promises";
import { errors, type Page, type Request } from "playwright";

function routeRendered() {
  if (location.href === "about:blank" || document.readyState === "loading" || !document.body) return false;
  const root = document.getElementById("root");
  if (root && !root.firstElementChild && !root.textContent?.trim()) return false;
  const alert = root?.querySelector('[role="alert"]');
  if (alert?.getClientRects().length && alert.textContent?.trim()) return true;
  const placeholders = document.querySelectorAll(
    '#root[aria-busy="true"], main[aria-busy="true"], [role="main"][aria-busy="true"], #root main[aria-label="Seiteninhalt"]:empty',
  );
  if (Array.from(placeholders).some((element) => element.getClientRects().length > 0) || document.fonts.status === "loading") return false;
  return !Array.from(document.images).some((image) => {
    if (image.complete) return false;
    const rect = image.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0 && rect.bottom > 0 && rect.right > 0 && rect.top < innerHeight && rect.left < innerWidth;
  });
}

export const loadLimitMs = 30_000;

export function viewReadiness(page: Page, origin: string) {
  const pending = new Set<Request>();
  let version = 0;
  page.on("request", (request) => {
    if (!["document", "script", "stylesheet"].includes(request.resourceType()) || new URL(request.url()).origin !== origin) return;
    if (request.frame() !== page.mainFrame()) return;
    pending.add(request);
    version++;
  });
  const finish = (request: Request) => pending.delete(request);
  page.on("requestfinished", finish);
  page.on("requestfailed", finish);
  page.on("framenavigated", (frame) => {
    if (frame === page.mainFrame()) version++;
  });
  return async () => {
    const start = performance.now();
    const deadline = start + loadLimitMs;
    let loadedAfter: number | null = null;
    while (performance.now() < deadline) {
      if (pending.size) {
        await pause(Math.min(25, deadline - performance.now()));
        continue;
      }
      try {
        const rendered = await page.waitForFunction(routeRendered, null, { polling: 25, timeout: Math.max(1, deadline - performance.now()) });
        await rendered.dispose();
      } catch (error) {
        if (error instanceof errors.TimeoutError) break;
        throw error;
      }
      if (pending.size || performance.now() > deadline) continue;
      const current = version;
      const detected = Math.round(performance.now() - start);
      await pause(250);
      try {
        const painted = await page.waitForFunction(
          () => new Promise<boolean>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve(true)))),
          null,
          { timeout: Math.max(100, deadline - performance.now()) },
        );
        await painted.dispose();
        if (current === version && !pending.size && (await page.evaluate(routeRendered))) {
          loadedAfter = detected;
          break;
        }
      } catch (error) {
        if (error instanceof errors.TimeoutError) break;
        if (!(error instanceof Error) || !error.message.includes("Execution context was destroyed")) throw error;
      }
    }
    return { loadedAfter, waited: Math.round(performance.now() - start) };
  };
}
