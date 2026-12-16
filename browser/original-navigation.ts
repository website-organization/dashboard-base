import { errors as playwrightErrors, type Page } from "playwright";
import type { OriginalAuditView } from "./original-types.js";

const navigations = new WeakMap<Page, { started: number; pending: Set<string> }>();

export async function originalNavigation(page: Page, url: string, errors: string[]): Promise<void> {
  const state = { started: Date.now(), pending: new Set<string>() };
  navigations.set(page, state);
  page.on("request", (request) => state.pending.add(request.url()));
  page.on("requestfinished", (request) => state.pending.delete(request.url()));
  page.on("requestfailed", (request) => state.pending.delete(request.url()));
  try {
    await page.goto(url, { waitUntil: "domcontentloaded", timeout: 30_000 });
  } catch (error) {
    if (!(error instanceof playwrightErrors.TimeoutError) || page.isClosed()) throw error;
    const usable = await page.evaluate(() => {
      const body = document.body;
      if (!body || document.readyState === "loading" || !body.getClientRects().length) return false;
      return Boolean(body.innerText.trim() || body.querySelector("img,svg,canvas,video,iframe"));
    });
    if (!usable) throw error;
    errors.push(`ORIGINAL_NAVIGATION_TIMEOUT: Seiteninhalt vorhanden; Navigation nach ${Date.now() - state.started} ms fortgesetzt.`);
  }
}

export async function originalRenderError(page: Page, error: unknown, width: number, requests: OriginalAuditView["requests"]): Promise<Error> {
  const message = error instanceof Error ? error.message : String(error);
  const state = navigations.get(page);
  const observation = await Promise.race([
    page
      .evaluate(() => ({
        ready: document.readyState,
        title: document.title.slice(0, 100),
        text_characters: document.body?.innerText.length ?? 0,
        images: document.images.length,
        loaded_images: [...document.images].filter((image) => image.complete && image.naturalWidth > 0).length,
      }))
      .catch(() => null),
    new Promise<null>((resolve) => setTimeout(() => resolve(null), 1000)),
  ]);
  const diagnostic = {
    url: page.url(),
    width,
    elapsed_ms: state ? Date.now() - state.started : null,
    document: observation,
    pending: [...(state?.pending ?? [])].slice(0, 6),
    requests: requests.length,
    archived: requests.filter((request) => request.status === "ARCHIVED").length,
    unavailable: requests.filter((request) => request.status !== "ARCHIVED").slice(-4),
  };
  return new Error(`${message.slice(0, 650)}; Browserdiagnose: ${JSON.stringify(diagnostic).slice(0, 1300)}`);
}

export async function originalClose(target: { close(): Promise<void> }): Promise<void> {
  await target.close().catch((error: unknown) => {
    const message = error instanceof Error ? error.message : String(error);
    process.stderr.write(`Originalbrowser-Bereinigung: ${message.slice(0, 400)}\n`);
  });
}
