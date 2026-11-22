import type { Page } from "playwright";

interface ZoomFrame {
  width: number;
  height: number;
  x: number;
  y: number;
}

export interface BookletZoom {
  image: string;
  before: ZoomFrame;
  enlarged: ZoomFrame;
  restored: ZoomFrame;
}

async function measurement(page: Page, image: string, minimum = 0, maximum = 100000): Promise<ZoomFrame> {
  const result = await page.waitForFunction(
    ({ image, minimum, maximum }) => {
      for (const img of document.images) {
        if ((img.currentSrc || img.src) !== image || !img.complete || !img.naturalWidth) continue;
        const b = img.getBoundingClientRect();
        if (b.width <= minimum || b.width >= maximum || b.height < 1) continue;
        const x = Math.max(1, Math.min(innerWidth - 1, b.x + b.width * 0.43));
        const y = Math.max(1, Math.min(innerHeight - 1, b.y + b.height * 0.4));
        const hit = document.elementFromPoint(x, y);
        if (hit && img.closest(".side-content")?.contains(hit)) return { width: b.width, height: b.height, x, y };
      }
      return false;
    },
    { image, minimum, maximum },
    { timeout: 3500 },
  );
  const frame = await result.jsonValue();
  if (!frame) throw new Error("ORIGINAL_BOOKLET_ZOOM_FRAME");
  return frame;
}

export async function bookletZoom(page: Page, width: number, images: string[]): Promise<BookletZoom> {
  const separate = await page.context().newPage();
  const target = Math.min(4, images.length);
  const image = images[target - 1];
  const address = new URL(page.url());
  address.hash = "p=" + String(target);
  const toggle = async (frame: ZoomFrame) => {
    if (width === 390) {
      await separate.touchscreen.tap(frame.x, frame.y);
      await separate.touchscreen.tap(frame.x, frame.y);
    } else await separate.mouse.dblclick(frame.x, frame.y);
  };
  try {
    await separate.goto(address.href, { waitUntil: "domcontentloaded", timeout: 6000 });
    const before = await measurement(separate, image);
    await toggle(before);
    await measurement(separate, image, before.width * 1.2);
    const handle = await separate.evaluateHandle(
      ({ url, minimum }) => [...document.images].find((img) => (img.currentSrc || img.src) === url && img.getBoundingClientRect().width > minimum),
      { url: image, minimum: before.width * 1.2 },
    );
    try {
      const element = handle.asElement();
      if (!element) throw new Error("ORIGINAL_BOOKLET_ENLARGED_IMAGE");
      await element.waitForElementState("stable", { timeout: 3000 });
    } finally {
      await handle.dispose();
    }
    const enlarged = await measurement(separate, image, before.width * 1.2);
    await toggle(enlarged);
    const restored = await measurement(separate, image, before.width * 0.99, before.width * 1.01);
    return { image, before, enlarged, restored };
  } finally {
    await separate.close();
  }
}
