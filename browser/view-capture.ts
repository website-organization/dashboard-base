import { setTimeout as pause } from "node:timers/promises";
import type { Frame, Page } from "playwright";
import type { IterationArtifacts } from "./iteration-artifacts.js";
import { loadLimitMs, viewReadiness } from "./view-readiness.js";

export interface WalkEvent {
  message: string;
  top: number;
  height: number;
  image?: Awaited<ReturnType<IterationArtifacts["write"]>>;
}

export async function viewCapture(page: Page, events: WalkEvent[], artifacts: IterationArtifacts, width: number, url: string) {
  const ready = viewReadiness(page, new URL(url).origin);
  const session = await page.context().newCDPSession(page);
  async function visibleFrame() {
    const deadline = performance.now() + 5000;
    while (performance.now() < deadline) {
      let onNavigate: ((frame: Frame) => void) | undefined;
      let timer: ReturnType<typeof setTimeout> | undefined;
      try {
        const retry = new Promise<null>((resolve) => {
          onNavigate = (frame) => {
            if (frame === page.mainFrame()) resolve(null);
          };
          page.on("framenavigated", onNavigate);
          timer = setTimeout(() => resolve(null), deadline - performance.now());
        });
        const frame = await Promise.race([retry, session.send("Page.captureScreenshot", { format: "jpeg", quality: 72 })]);
        if (frame) return frame;
      } catch (error) {
        if (!(error instanceof Error) || !error.message.includes("Unable to capture screenshot")) throw error;
        await pause(16);
      } finally {
        clearTimeout(timer);
        if (onNavigate) page.off("framenavigated", onNavigate);
      }
    }
    throw new Error("Chromium konnte den sichtbaren Bildschirminhalt nicht aufnehmen");
  }
  async function screenshot(label: string, action?: string) {
    const metrics =
      page.url() === "about:blank"
        ? undefined
        : session.send("Page.getLayoutMetrics").then(
            (layout) => ({ top: Math.round(layout.cssVisualViewport.pageY), height: layout.cssContentSize.height }),
            () => undefined,
          );
    const frame = await visibleFrame();
    const image = await artifacts.write(width, Buffer.from(frame.data, "base64"));
    const position = (await Promise.race([metrics, Promise.resolve(undefined)])) ?? { top: 0, height: page.viewportSize()?.height ?? 0 };
    const path = new URL(page.url());
    const message = action ? `„${action}“ angeklickt · ${path.pathname}${path.hash}` : "Seitenansicht";
    events.push({ message: `${message} · ${label}`, ...position, image });
  }
  async function capture(action?: string) {
    await screenshot("Sofortaufnahme", action);
    const { loadedAfter, waited } = await ready();
    const state = loadedAfter === null ? `Nach ${loadLimitMs / 1000} s noch nicht geladen` : `Geladen nach ${loadedAfter} ms`;
    await screenshot(`Zweite Aufnahme · ${state} · Wartezeit ${waited} ms`, action);
  }
  return { ready, capture };
}
