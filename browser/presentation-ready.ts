import { setTimeout } from "node:timers/promises";
import type { Page } from "playwright";

function presentationIsReady(scope: "page" | "viewport") {
  if (document.readyState === "loading" || document.fonts.status === "loading") return false;
  const application = document.getElementById("root");
  if (application && (!application.firstElementChild || application.textContent?.trim() === "Seite wird geladen …")) return false;
  const roots = document.querySelectorAll<HTMLElement>("[data-panorama-fit-frame], .panorama:has(.panorama-view)");
  const pendingImages = [...document.images].filter((image) => {
    if (image.complete && image.naturalWidth > 0) return false;
    const bounds = image.getBoundingClientRect();
    if (bounds.width <= 0 || bounds.height <= 0) return false;
    for (let current: Element | null = image; current; current = current.parentElement) {
      const style = getComputedStyle(current);
      if (style.display === "none" || style.visibility !== "visible" || Number(style.opacity) === 0) return false;
    }
    return true;
  });
  const pending = [...pendingImages, ...[...roots].filter((root) => root.dataset.panoramaReady !== "true")];
  if (!pending.length) return true;
  if (scope === "page") return false;
  return new Promise<boolean>((resolve) => {
    const observer = new IntersectionObserver((entries) => {
      observer.disconnect();
      resolve(entries.every((entry) => entry.intersectionRect.width <= 0 || entry.intersectionRect.height <= 0));
    });
    for (const element of pending) observer.observe(element);
  });
}

export async function waitPresentationFrames(page: Page, scope: "page" | "viewport"): Promise<void> {
  try {
    for (const frame of page.frames()) {
      if (frame !== page.mainFrame()) {
        const embedding = await frame.frameElement();
        if (!(await embedding.isVisible())) continue;
        if (scope === "viewport") {
          const visible = await embedding.evaluate(
            (element) =>
              element instanceof Element &&
              new Promise<boolean>((resolve) => {
                const observer = new IntersectionObserver(([entry]) => {
                  observer.disconnect();
                  resolve(entry.intersectionRect.width > 0 && entry.intersectionRect.height > 0);
                });
                observer.observe(element);
              }),
          );
          if (!visible) continue;
        }
        const source = await embedding.getAttribute("src");
        if (source?.trim() && source !== "about:blank") {
          await frame.waitForURL((url) => url.href !== "about:blank", { waitUntil: "domcontentloaded", timeout: 15_000 });
        }
      }
      if (scope === "page") {
        await frame.waitForFunction(presentationIsReady, scope, { timeout: 15_000, polling: 100 });
      } else {
        const deadline = Date.now() + 15_000;
        while (!(await frame.evaluate(presentationIsReady, scope))) {
          if (Date.now() >= deadline) throw new Error("FUNCTION_PRESENTATION_NOT_READY");
          await setTimeout(100);
        }
      }
    }
    await page.evaluate(() => new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
  } catch {
    throw new Error("FUNCTION_PRESENTATION_NOT_READY");
  }
}

export async function waitPresentationReady(page: Page, scope: "page" | "viewport" = "page"): Promise<void> {
  await waitPresentationFrames(page, scope);
  const deadline = Date.now() + 5000;
  let previous = "";
  let stableSince = Date.now();
  while (Date.now() <= deadline) {
    const geometry = await page.evaluate(() =>
      JSON.stringify([
        innerWidth,
        document.documentElement.scrollHeight,
        ...[...document.querySelectorAll("iframe")].map((frame) => [frame.clientWidth, frame.clientHeight]),
      ]),
    );
    if (geometry !== previous) {
      previous = geometry;
      stableSince = Date.now();
    } else if (Date.now() - stableSince >= 250) return;
    await setTimeout(50);
  }
  throw new Error("FUNCTION_PRESENTATION_UNSTABLE_LAYOUT");
}
