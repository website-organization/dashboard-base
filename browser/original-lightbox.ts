import type { Page } from "playwright";
import type { OriginalAuditView } from "./original-types.js";
import type { OriginalLightboxObservation, OriginalLightboxState } from "./original-lightbox-types.js";
import { emptyOriginalLightboxControl } from "./original-lightbox-empty.js";

const scriptSha256 = "b017357128f9bb2b0cfd58302a9effb4ad8d9b87d49e65a3c8198517afc3b3bb";

async function lightboxMedia(page: Page, url: string, expanded = false): Promise<OriginalLightboxState["media"]> {
  await page.waitForFunction(
    ({ url, expanded }) => {
      const image = document.querySelector<HTMLImageElement>("#fullResImage");
      if (!image || (image.currentSrc || image.src) !== url || !image.complete || !image.naturalWidth) return false;
      const box = image.getBoundingClientRect();
      if (box.width <= 0 || box.height <= 0) return false;
      if (expanded && (Math.abs(box.width - image.naturalWidth) > 1 || Math.abs(box.height - image.naturalHeight) > 1)) return false;
      for (let parent: Element | null = image; parent; parent = parent.parentElement) {
        const style = getComputedStyle(parent);
        if (style.display === "none" || style.visibility !== "visible" || Number(style.opacity) !== 1) return false;
      }
      return true;
    },
    { url, expanded },
    { timeout: 10_000 },
  );
  return page.locator("#fullResImage").evaluate(async (node) => {
    if (!(node instanceof HTMLImageElement)) throw new Error("ORIGINAL_LIGHTBOX_IMAGE_TYPE");
    await node.decode();
    const box = node.getBoundingClientRect();
    return {
      url: node.currentSrc || node.src,
      alt: node.alt,
      width: Math.round(box.width),
      height: Math.round(box.height),
      natural_width: node.naturalWidth,
      natural_height: node.naturalHeight,
    };
  });
}

export async function originalLightbox(page: Page, requests: OriginalAuditView["requests"]): Promise<OriginalLightboxObservation | undefined> {
  const links = page.locator('a[rel^="lightbox" i]');
  const controls = await links.evaluateAll((nodes) =>
    nodes.map((node) => ({ url: (node as HTMLAnchorElement).href, group: node.getAttribute("rel") ?? "" })),
  );
  if (!controls.length) return undefined;
  if (controls.length > 32) throw new Error("ORIGINAL_LIGHTBOX_STATE_LIMIT");
  if (!requests.some((entry) => entry.resource_type === "script" && entry.status === "ARCHIVED" && entry.sha256 === scriptSha256))
    throw new Error("ORIGINAL_LIGHTBOX_UNVERIFIED_SCRIPT");
  const states: OriginalLightboxState[] = [];
  const unavailable: NonNullable<OriginalLightboxObservation["unavailable"]> = [];
  for (const [control, target] of controls.entries()) {
    const empty = await emptyOriginalLightboxControl(links.nth(control));
    if (empty) {
      unavailable.push({ control, ...target, reason: "EMPTY_CONTROL", at: Date.now(), ...empty });
      continue;
    }
    await links.nth(control).click({ timeout: 10_000 });
    const opened: OriginalLightboxState[] = [
      { control, ...target, action: "OPEN_LINK", at: Date.now(), closed_at: 0, media: await lightboxMedia(page, target.url) },
    ];
    const expand = page.locator("a.pp_expand:visible");
    if (await expand.count()) {
      await expand.first().click({ timeout: 10_000 });
      opened.push({
        control,
        ...target,
        action: "EXPAND_IMAGE",
        at: Date.now(),
        closed_at: 0,
        media: await lightboxMedia(page, target.url, true),
      });
    }
    await page.locator("a.pp_close:visible").first().click({ timeout: 10_000 });
    await page.locator(".pp_pic_holder").waitFor({ state: "hidden", timeout: 10_000 });
    const closed = Date.now();
    states.push(...opened.map((state) => ({ ...state, closed_at: closed })));
  }
  await page.evaluate(() => scrollTo(0, 0));
  return { policy: 1, provider: "PRETTYPHOTO", script_sha256: scriptSha256, states, ...(unavailable.length ? { unavailable } : {}) };
}
