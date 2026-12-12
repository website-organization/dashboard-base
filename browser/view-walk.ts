import type { Page } from "playwright";
import { setTimeout as pause } from "node:timers/promises";
import type { IterationArtifacts } from "./iteration-artifacts.js";
import { viewReadiness } from "./view-readiness.js";

type ImageFile = Awaited<ReturnType<IterationArtifacts["write"]>>;
export interface WalkEvent {
  message: string;
  top: number;
  height: number;
  image?: ImageFile;
}

async function position(page: Page) {
  return page.evaluate(() => ({
    top: Math.round(window.scrollY),
    height: document.documentElement.scrollHeight,
    viewport: window.innerHeight,
  }));
}

const controls = "summary, button, [role=button][aria-expanded], [role=tab], a[href]";

async function sampleControl(page: Page, tried: Set<number>) {
  const elements = page.locator(controls);
  const candidates = await elements.evaluateAll((items) =>
    items.flatMap((item, index) => {
      const rect = item.getBoundingClientRect();
      const label = (item.getAttribute("aria-label") || item.textContent || "").trim().slice(0, 100);
      const anchor = item instanceof HTMLAnchorElement;
      if (!label || !rect.width || rect.top < 0 || rect.bottom > innerHeight || item.closest("form") || item.matches(":disabled")) return [];
      if (anchor && (item.origin !== location.origin || item.target || item.hasAttribute("download"))) return [];
      if (anchor && !(item.hash && item.pathname === location.pathname) && !item.pathname.endsWith(".html")) return [];
      if (item instanceof HTMLButtonElement && item.form) return [];
      if (!item.contains(document.elementFromPoint(rect.x + rect.width / 2, rect.y + rect.height / 2))) return [];
      return [{ index, label, link: anchor, reversible: item.tagName === "SUMMARY" || item.hasAttribute("aria-expanded") }];
    }),
  );
  const remaining = candidates.filter(({ index }) => !tried.has(index));
  const candidate = remaining.find((item) => !item.link) ?? remaining[0];
  if (!candidate) return;
  tried.add(candidate.index);
  return { ...candidate, element: elements.nth(candidate.index) };
}

export async function walkPage(page: Page, events: WalkEvent[], artifacts: IterationArtifacts, width: number, url: string) {
  const ready = viewReadiness(page, new URL(url).origin);
  const response = await page.goto(url, { waitUntil: "domcontentloaded" });
  if (!response || [401, 403].includes(response.status())) throw new Error("Vorschauzugriff fehlgeschlagen");
  let location = await position(page);
  events.push({ message: `Seite geöffnet · HTTP ${response.status()}`, ...location });
  const tried = new Set<number>();
  async function capture(label?: string) {
    await ready();
    location = await position(page);
    const jpeg = await page.screenshot({ type: "jpeg", quality: 72, timeout: 5000 });
    const image = await artifacts.write(width, jpeg);
    const path = new URL(page.url());
    const message = label ? `„${label}“ angeklickt · ${path.pathname}${path.hash}` : "Seitenansicht";
    events.push({ message, top: location.top, height: location.height, image });
  }
  let nextImage = 0;
  while (true) {
    location = await position(page);
    const bottom = location.top + location.viewport >= location.height - 2;
    if (location.top >= nextImage || bottom) {
      await capture();
      nextImage = location.top + Math.max(location.viewport * 0.7, location.height / 20);
    }
    const original = location.top;
    const candidate = tried.size < 5 ? await sampleControl(page, tried) : undefined;
    if (candidate) {
      try {
        await candidate.element.click({ timeout: 2000 });
        await capture(candidate.label);
        if (page.url().split("#")[0] !== url.split("#")[0]) {
          await page.goto(url, { waitUntil: "domcontentloaded" });
          await ready();
        } else if (candidate.reversible && (await candidate.element.isVisible())) await candidate.element.click({ timeout: 1500 });
      } catch (error) {
        events.push({
          message: `Bedienversuch „${candidate.label}“: ${String(error).split("\n")[0].slice(0, 240)}`,
          top: original,
          height: location.height,
        });
      }
      await page.evaluate((top) => window.scrollTo({ top, behavior: "instant" }), original);
    }
    location = await position(page);
    if (location.top + location.viewport >= location.height - 2) {
      await pause(250);
      const settled = await position(page);
      if (settled.top + settled.viewport >= settled.height - 2) return "bottom";
    }
    await page.evaluate((top) => window.scrollTo({ top, behavior: "instant" }), original + Math.floor(location.viewport * 0.85));
    await pause(120);
    location = await position(page);
    if (location.top <= original) {
      events.push({ message: "Scrollposition blieb beim Weiterblättern unverändert", top: location.top, height: location.height });
      return "scroll_stalled";
    }
  }
}
