import { setTimeout } from "node:timers/promises";
import type { Page } from "playwright";

export async function preparePresentationLayout(page: Page): Promise<void> {
  const deadline = Date.now() + 15_000;
  let previous = "";
  let stableSince = Date.now();
  while (Date.now() <= deadline) {
    const state = await page.evaluate(() => {
      const visible = (element: Element) => {
        const bounds = element.getBoundingClientRect();
        if (bounds.width <= 0 || bounds.height <= 0) return false;
        for (let node: Element | null = element; node; node = node.parentElement) {
          const style = getComputedStyle(node);
          if (
            style.display === "none" ||
            style.visibility !== "visible" ||
            Number(style.opacity) === 0 ||
            node.getAttribute("aria-hidden") === "true"
          )
            return false;
        }
        return true;
      };
      const application = document.getElementById("root");
      const loading = [...document.querySelectorAll('[role="status"], [aria-busy="true"]')].some(
        (element) =>
          visible(element) &&
          (element.getAttribute("aria-busy") === "true" || /(?:wird|werden)\s+geladen|loading|bitte warten/iu.test(element.textContent ?? "")),
      );
      return {
        pending: document.readyState === "loading" || !!(application && !application.firstElementChild) || loading,
        geometry: JSON.stringify([innerWidth, document.documentElement.scrollHeight, document.images.length, application?.childElementCount]),
      };
    });
    if (state.geometry !== previous || state.pending) {
      previous = state.geometry;
      stableSince = Date.now();
      await page.evaluate(async () => {
        await document.fonts.ready;
        for (let top = 0; top < Math.min(document.documentElement.scrollHeight, 24000); top += innerHeight) {
          scrollTo({ top, behavior: "instant" });
          await new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve())));
        }
        scrollTo({ top: 0, behavior: "instant" });
      });
    } else if (Date.now() - stableSince >= 250) return;
    await setTimeout(50);
  }
  throw new Error("FUNCTION_PRESENTATION_NOT_READY");
}
