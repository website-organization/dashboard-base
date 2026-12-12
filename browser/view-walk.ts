import { errors, type Page } from "playwright";
import { setTimeout as pause } from "node:timers/promises";
import type { IterationArtifacts } from "./iteration-artifacts.js";
import { viewCapture, type WalkEvent } from "./view-capture.js";
import { loadLimitMs } from "./view-readiness.js";

async function openPage(page: Page, url: string) {
  try {
    const response = await page.goto(url, { waitUntil: "commit", timeout: loadLimitMs });
    if (!response || [401, 403].includes(response.status())) throw new Error("Vorschauzugriff fehlgeschlagen");
    return response;
  } catch (error) {
    if (error instanceof errors.TimeoutError) return null;
    throw error;
  }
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
  const { ready, capture } = await viewCapture(page, events, artifacts, width, url);
  const [response] = await Promise.all([openPage(page, url), capture()]);
  if (!response) return "load_timeout";
  let location = await position(page);
  events.unshift({ message: `Seite geöffnet · HTTP ${response.status()}`, ...location });
  const tried = new Set<number>();
  const nextPosition = () => location.top + Math.max(location.viewport * 0.7, location.height / 20);
  let nextImage = nextPosition();
  while (true) {
    const original = location.top;
    const candidate = tried.size < 5 ? await sampleControl(page, tried) : undefined;
    if (candidate) {
      try {
        await candidate.element.click({ timeout: 2000, noWaitAfter: true });
        await capture(candidate.label);
        if (page.url().split("#")[0] !== url.split("#")[0]) {
          if (!(await openPage(page, url))) return "load_timeout";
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
    location = await position(page);
    if (location.top <= original) {
      await pause(120);
      location = await position(page);
    }
    if (location.top <= original) {
      events.push({ message: "Scrollposition blieb beim Weiterblättern unverändert", top: location.top, height: location.height });
      return "scroll_stalled";
    }
    if (location.top >= nextImage || location.top + location.viewport >= location.height - 2) {
      await capture();
      location = await position(page);
      nextImage = nextPosition();
    }
  }
}
