import { createHash } from "node:crypto";
import type { Page } from "playwright";
import { catalogBody } from "./original-catalog-payload.js";
import type { OriginalCatalogObservation, OriginalCatalogState } from "./original-catalog-types.js";
import type { OriginalAuditPayload, OriginalAuditView } from "./original-types.js";

const scriptSha256 = "144b86ccb248aa9f2424382ac3bcc05c725e14b3579ae1f68a71a9a7c9af4d76";

const scriptResponseSha256 = "e53573b30fd4ebe5586b9541f3ada02ae684d1a200b2cf985494b9f3a3aa355a";

export async function originalCatalog(
  page: Page,
  payload: OriginalAuditPayload,
  requests: OriginalAuditView["requests"],
): Promise<OriginalCatalogObservation | undefined> {
  if (!payload.catalogs) return undefined;
  const script = requests.find(
    (entry) =>
      entry.resource_type === "script" && entry.status === "ARCHIVED" && (entry.sha256 === scriptSha256 || entry.sha256 === scriptResponseSha256),
  );
  if (!script?.sha256) throw new Error("ORIGINAL_CATALOG_UNVERIFIED_SCRIPT");
  const states: OriginalCatalogState[] = [];
  for (const target of payload.catalogs) {
    const links = page.locator("a[href]");
    const index = await links.evaluateAll((nodes, trigger) => nodes.findIndex((node) => node.getAttribute("href") === trigger), target.trigger);
    if (index < 0) throw new Error("ORIGINAL_CATALOG_CONTROL_MISSING");
    const at = Date.now();
    const body = catalogBody(target);
    const [received] = await Promise.all([
      page.waitForResponse((entry) => entry.url() === target.url && entry.request().postData() === body, { timeout: 10_000 }),
      links.nth(index).click({ timeout: 10_000 }),
    ]);
    if (
      received.status() !== 200 ||
      createHash("sha256")
        .update(await received.body())
        .digest("hex") !== target.response_sha256
    )
      throw new Error("ORIGINAL_CATALOG_RESPONSE_CHANGED");
    const selector = "#kat" + String(target.category);
    await page.waitForFunction(
      (selector) => {
        const node = document.querySelector(selector);
        if (!(node instanceof HTMLElement) || node.style.overflow === "hidden") return false;
        for (let parent: Element | null = node; parent; parent = parent.parentElement) {
          const style = getComputedStyle(parent);
          if (style.display === "none" || style.visibility !== "visible" || Number(style.opacity) !== 1) return false;
        }
        return !node.getAnimations({ subtree: true }).some((animation) => animation.playState === "running");
      },
      selector,
      { timeout: 10_000 },
    );
    const captured = await page.locator(selector).evaluate(async (node) => {
      const normalize = (value: string): string => value.normalize("NFKC").replace(/\s+/gu, " ").trim();
      const media = [];
      for (const image of node.querySelectorAll("img")) {
        await image.decode();
        const box = image.getBoundingClientRect();
        if (box.width > 0 && box.height > 0)
          media.push({
            url: image.currentSrc || image.src,
            alt: image.alt,
            width: Math.round(box.width),
            height: Math.round(box.height),
            natural_width: image.naturalWidth,
            natural_height: image.naturalHeight,
          });
      }
      return {
        texts: [normalize((node as HTMLElement).innerText)].filter(Boolean),
        links: [...node.querySelectorAll<HTMLAnchorElement>("a[href]")].map((link) => ({ url: link.href, text: normalize(link.innerText) })),
        media,
      };
    });
    states.push({ ...target, at, captured_at: Date.now(), request_body_sha256: createHash("sha256").update(body).digest("hex"), ...captured });
  }
  await page.evaluate(() => scrollTo(0, 0));
  return { policy: 1, script_sha256: scriptSha256, script_response_sha256: script.sha256, states };
}
