import { setTimeout } from "node:timers/promises";
import type { Page } from "playwright";

export async function waitPresentationReady(page: Page): Promise<void> {
  try {
    for (const frame of page.frames()) {
      if (frame !== page.mainFrame()) {
        const embedding = await frame.frameElement();
        if (!(await embedding.isVisible())) continue;
        const source = await embedding.getAttribute("src");
        if (source?.trim() && source !== "about:blank") {
          await frame.waitForURL((url) => url.href !== "about:blank", { waitUntil: "domcontentloaded", timeout: 15_000 });
        }
      }
      await frame.waitForFunction(
        () => {
          if (document.readyState === "loading" || document.fonts.status === "loading") return false;
          const application = document.getElementById("root");
          if (application && (!application.firstElementChild || application.textContent?.trim() === "Seite wird geladen …")) return false;
          const roots = document.querySelectorAll<HTMLElement>("[data-panorama-fit-frame], .panorama:has(.panorama-view)");
          if ([...roots].some((root) => root.dataset.panoramaReady !== "true")) return false;
          return [...document.images].every((image) => {
            const bounds = image.getBoundingClientRect();
            if (bounds.width <= 0 || bounds.height <= 0) return true;
            for (let current: Element | null = image; current; current = current.parentElement) {
              const style = getComputedStyle(current);
              if (style.display === "none" || style.visibility !== "visible" || Number(style.opacity) === 0) return true;
            }
            return image.complete && image.naturalWidth > 0;
          });
        },
        null,
        { timeout: 15_000, polling: 100 },
      );
    }
    await page.evaluate(() => new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
  } catch {
    throw new Error("FUNCTION_PRESENTATION_NOT_READY");
  }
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
