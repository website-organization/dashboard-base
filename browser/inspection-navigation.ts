import { setTimeout } from "node:timers/promises";
import type { Page, Request } from "playwright";

const navigation = new WeakMap<Page, { pending: Set<Request>; changed: number }>();

export function trackInspectionNavigation(page: Page): void {
  const state = { pending: new Set<Request>(), changed: Date.now() };
  navigation.set(page, state);
  page.on("request", (request) => {
    if (!request.isNavigationRequest()) return;
    try {
      if (!request.frame().parentFrame()) return;
    } catch {
      return;
    }
    state.pending.add(request);
    state.changed = Date.now();
  });
  const finish = (request: Request) => {
    if (state.pending.delete(request)) state.changed = Date.now();
  };
  page.on("requestfinished", finish);
  page.on("requestfailed", finish);
  page.on("framenavigated", (frame) => {
    if (frame.parentFrame()) state.changed = Date.now();
  });
}

export async function waitInspectionNavigation(page: Page): Promise<void> {
  const state = navigation.get(page);
  if (!state) return;
  const deadline = Date.now() + 15_000;
  while (Date.now() < deadline) {
    if (!state.pending.size && Date.now() - state.changed >= 250) return;
    await setTimeout(50);
  }
  throw new Error("INSPECTION_FRAME_NAVIGATION_NOT_READY");
}
