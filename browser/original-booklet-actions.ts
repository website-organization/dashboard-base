import type { Page } from "playwright";
import type { BookletTarget } from "./original-booklet-targets.js";

export interface BookletAction {
  index: number;
  at: number;
  targets: string[];
  closed: boolean;
  issue: string | null;
}

async function hotspot(page: Page, image: string, target: BookletTarget) {
  const handle = await page.waitForFunction(
    ({ image, point }) => {
      for (const img of document.images) {
        if ((img.currentSrc || img.src) !== image || !img.complete) continue;
        const box = img.getBoundingClientRect();
        if (box.width < 1 || box.height < 1) continue;
        const x = box.x + box.width * point[0];
        const y = box.y + box.height * point[1];
        const hit = document.elementFromPoint(x, y);
        const layer = hit?.closest('[id^="animation"]');
        if (layer && layer !== hit && img.closest(".side-content")?.contains(layer)) return { x, y };
      }
      return false;
    },
    { image, point: target.point },
    { timeout: 3200 },
  );
  const point = await handle.jsonValue();
  if (!point) throw new Error("ORIGINAL_BOOKLET_HOTSPOT");
  return point;
}

async function activate(page: Page, width: number, point: { x: number; y: number }) {
  if (width === 390) await page.touchscreen.tap(point.x, point.y);
  else await page.mouse.click(point.x, point.y);
}

async function displayedPhoto(page: Page, expected: string) {
  const handle = await page.waitForFunction(
    (expected) => {
      const target = new URL(expected);
      for (const image of document.images) {
        const actual = new URL(image.currentSrc || image.src || document.baseURI);
        if (actual.origin !== target.origin || actual.pathname !== target.pathname || (target.search && target.search !== actual.search)) continue;
        if (!image.complete || !image.naturalWidth || !image.naturalHeight) continue;
        const b = image.getBoundingClientRect();
        const x = b.x + b.width / 2;
        const y = b.y + b.height / 2;
        if (b.width > 0 && b.height > 0 && document.elementsFromPoint(x, y).includes(image)) return actual.href;
      }
      return false;
    },
    expected,
    { timeout: 2500 },
  );
  const url = await handle.jsonValue();
  if (!url) throw new Error("ORIGINAL_BOOKLET_PHOTO");
  return url;
}

export async function bookletAction(page: Page, width: number, image: string, target: BookletTarget, index: number): Promise<BookletAction> {
  const result: BookletAction = { index, at: Date.now(), targets: [], closed: false, issue: null };
  const existing = new Set(page.context().pages());
  try {
    const point = await hotspot(page, image, target);
    if (target.kind === "LINK") {
      const destinations = new Set(target.urls.map((url) => new URL(url).href));
      const session = await page.context().newCDPSession(page);
      const navigation = new Promise<string>((resolve) => {
        session.on("Page.windowOpen", (event) => destinations.has(event.url) && resolve(event.url));
        session.on("Page.frameRequestedNavigation", (event) => destinations.has(event.url) && resolve(event.url));
      });
      try {
        await session.send("Page.enable");
        const response = page.context().waitForEvent("response", {
          predicate: (reply) => destinations.has(reply.url()) && reply.status() === 200 && reply.request().method() === "GET",
          timeout: 4000,
        });
        const loaded = response.then((reply) => reply.url());
        const observed = (target.urls[0].startsWith("mailto:") ? Promise.race([navigation, loaded]) : loaded).catch(() => null);
        await activate(page, width, point);
        const url = await observed;
        if (!url) throw new Error("ORIGINAL_BOOKLET_LINK");
        result.targets.push(url);
      } finally {
        await session.detach();
      }
    } else {
      await activate(page, width, point);
      result.targets.push(await displayedPhoto(page, target.urls[0]));
      if (target.urls.length !== 1) throw new Error("ORIGINAL_BOOKLET_GALLERY_SEQUENCE");
    }
  } catch (error) {
    result.issue = error instanceof Error ? error.message.slice(0, 400) : "ORIGINAL_BOOKLET_ACTION";
  } finally {
    for (const popup of page.context().pages()) if (!existing.has(popup)) await popup.close();
    if (target.kind === "PHOTO") {
      const close = page.locator('img[src$="/closecat.png"]:visible').last();
      try {
        if (width === 390) await close.tap({ timeout: 1800 });
        else await close.click({ timeout: 1800 });
        await close.waitFor({ state: "hidden", timeout: 1600 });
        result.closed = true;
      } catch {
        result.issue ??= "ORIGINAL_BOOKLET_GALLERY_CLOSE";
      }
    }
  }
  return result;
}
