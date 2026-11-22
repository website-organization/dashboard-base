import type { Locator, Page } from "playwright";
import type { CollectionSession } from "./collection-session.js";
import type { FunctionCollectionContract } from "./collection-types.js";

export async function checkCollectionPrint(
  page: Page,
  root: Locator,
  contract: FunctionCollectionContract,
  session: CollectionSession,
): Promise<void> {
  const panel = root.locator(".collection-print");
  await panel.locator("summary").click();
  const mobile = (page.viewportSize()?.width ?? 0) <= 390;
  const format = panel.locator("select").nth(0);
  const orientation = panel.locator("select").nth(1);
  const scale = panel.locator('input[type="range"]');
  if (
    (await format.locator("option").allTextContents()).join() !== "A4,US Letter" ||
    (await scale.getAttribute("min")) !== "50" ||
    (await scale.getAttribute("max")) !== "150"
  )
    throw new Error("FUNCTION_COLLECTION_PRINT_OPTIONS");
  await format.selectOption(mobile ? "letter" : "A4");
  await orientation.selectOption(mobile ? "portrait" : "landscape");
  await scale.fill(mobile ? "150" : "100");
  const observed = await page.evaluateHandle(() => {
    const state = { frames: new Set<Window>(), stop: () => observer.disconnect() };
    const observer = new MutationObserver(() => {
      for (const element of document.querySelectorAll<HTMLIFrameElement>(".collection-print-frame")) {
        const win = element.contentWindow;
        win?.addEventListener(
          "beforeprint",
          (event) => {
            if (event.isTrusted) state.frames.add(win);
          },
          { once: true },
        );
      }
    });
    observer.observe(document.body, { childList: true });
    return state;
  });
  try {
    await session.checkPrintedPage(page, contract, async () => {
      await panel.locator('[data-collection-action="print"]').click();
      await page.waitForFunction((state) => state.frames.size === 1, observed);
      const proof = await page.locator("body > iframe.collection-print-frame").evaluate((element: HTMLIFrameElement) => {
        const doc = element.contentDocument;
        if (!doc) throw new Error("FUNCTION_COLLECTION_PRINT_DOCUMENT");
        const map = doc.querySelector("main");
        return {
          title: doc.title,
          heading: doc.querySelector("h1")?.textContent,
          footer: doc.querySelector("footer")?.textContent,
          width: doc.body.clientWidth,
          height: doc.body.clientHeight,
          entries: [...doc.querySelectorAll("main circle title")].map((item) => item.textContent),
          images: [...doc.images].map((image) => (image.complete && image.naturalWidth > 0 ? image.currentSrc : "")),
          fits: Boolean(map?.clientHeight && map.clientWidth && map.getBoundingClientRect().bottom < doc.body.clientHeight),
        };
      });
      if (
        proof.title !== contract.title ||
        proof.heading !== contract.title ||
        !proof.footer?.trim() ||
        !proof.fits ||
        proof.width < proof.height !== mobile ||
        JSON.stringify(proof.entries) !== JSON.stringify(contract.entries.map((entry) => entry.name)) ||
        !proof.images.length ||
        !proof.images.every((url) => session.images.has(url))
      )
        throw new Error("FUNCTION_COLLECTION_PRINT_CONTENT");
    });
  } finally {
    await observed.evaluate((state) => state.stop());
    await observed.dispose();
    await panel.locator("summary").click();
  }
}
