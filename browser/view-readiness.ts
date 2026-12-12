import { setTimeout as pause } from "node:timers/promises";
import type { Page, Request } from "playwright";

function routeRendered() {
  if (document.readyState === "loading" || !document.body) return false;
  const root = document.getElementById("root");
  if (root && !root.firstElementChild && !root.textContent?.trim()) return false;
  const alert = root?.querySelector('[role="alert"]');
  if (alert?.getClientRects().length && alert.textContent?.trim()) return true;
  const placeholders = document.querySelectorAll(
    '#root[aria-busy="true"], main[aria-busy="true"], [role="main"][aria-busy="true"], #root main[aria-label="Seiteninhalt"]:empty',
  );
  return !Array.from(placeholders).some((element) => element.getClientRects().length > 0);
}

export function viewReadiness(page: Page, origin: string) {
  const pending = new Set<Request>();
  let changed = performance.now();
  page.on("request", (request) => {
    if (!["script", "stylesheet"].includes(request.resourceType()) || new URL(request.url()).origin !== origin) return;
    if (request.frame() !== page.mainFrame()) return;
    pending.add(request);
    changed = performance.now();
  });
  const finish = (request: Request) => {
    if (pending.delete(request)) changed = performance.now();
  };
  page.on("requestfinished", finish);
  page.on("requestfailed", finish);
  page.on("framenavigated", (frame) => {
    if (frame === page.mainFrame()) changed = performance.now();
  });
  return async () => {
    while (true) {
      await page.waitForFunction(routeRendered, null, { polling: 100, timeout: 0 });
      if (!pending.size && performance.now() - changed >= 250) {
        await page.evaluate(() => new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
        if (!pending.size && performance.now() - changed >= 250 && (await page.evaluate(routeRendered))) return;
      }
      await pause(80);
    }
  };
}
