import type { Page } from "playwright";

export async function checkNavigationRestoration(page: Page, mounts: string[]): Promise<void> {
  const restored = await page.evaluate(async (selectors) => {
    const snapshot = (selector: string): string | undefined => {
      const roots = document.querySelectorAll(selector);
      if (roots.length !== 1) return undefined;
      const root = roots[0];
      const links = [...root.querySelectorAll<HTMLAnchorElement>(":is(nav, [role=navigation]) a[href]")];
      if (!links.length) return undefined;
      const visible = (node: Element): boolean => {
        const box = node.getBoundingClientRect();
        return box.width > 0 && box.height > 0 && node.checkVisibility({ opacityProperty: true, visibilityProperty: true });
      };
      return JSON.stringify({
        links: links.map((link) => [link.textContent, link.href, link.hreflang, link.getAttribute("aria-current"), visible(link)]),
        submenus: [...root.querySelectorAll(":is(nav, [role=navigation]) details > summary")].map((summary) => [
          summary.textContent,
          summary.getAttribute("aria-label"),
          visible(summary),
        ]),
      });
    };
    const before = selectors.map(snapshot);
    if (before.some((value) => value === undefined)) return false;
    window.dispatchEvent(new PageTransitionEvent("pagehide", { persisted: true }));
    window.dispatchEvent(new PageTransitionEvent("pageshow", { persisted: true }));
    await new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve())));
    return selectors.every((selector, index) => snapshot(selector) === before[index]);
  }, mounts);
  if (!restored) throw new Error("FUNCTION_NAVIGATION_RESTORATION_FAILED");
}
