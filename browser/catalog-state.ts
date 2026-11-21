import type { Locator, Page } from "playwright";
import type { CatalogEntryContract, FunctionCatalogContract } from "./catalog-types.js";
import { checkReadableLayout } from "./layout.js";

export const catalogText = (value: string): string => value.normalize("NFKC").replace(/\s+/gu, " ").trim();

export async function checkCatalogState(
  page: Page,
  root: Locator,
  entry: CatalogEntryContract,
  contract: FunctionCatalogContract,
  images: Map<string, string>,
): Promise<Locator> {
  const trigger = root.locator(`[data-source-catalog-trigger="${entry.id}"]`);
  if ((await trigger.count()) !== 1 || catalogText(await trigger.innerText()) !== catalogText(entry.label))
    throw new Error("FUNCTION_CATALOG_TRIGGER_CHANGED");
  const panel = root.locator(`[data-source-catalog="${entry.id}"]`);
  for (const [target, identifier] of [
    [trigger, entry.anchors.trigger],
    [panel, entry.anchors.panel],
  ] as const) {
    if (identifier === null) continue;
    if ((await target.getAttribute("id")) !== identifier) throw new Error("FUNCTION_CATALOG_ANCHOR_CHANGED");
    const count = await page.locator("[id]").evaluateAll((nodes, id) => nodes.filter((node) => node.id === id).length, identifier);
    if (count !== 1) throw new Error("FUNCTION_CATALOG_ANCHOR_DUPLICATE");
  }
  await trigger.click();
  await panel.waitFor({ state: "visible" });
  await page.waitForFunction(
    (selector) => !!document.querySelector(selector)?.textContent?.trim(),
    `${contract.selector} [data-source-catalog="${entry.id}"]`,
  );
  if ((await root.locator("details[open]").count()) !== 1) throw new Error("FUNCTION_CATALOG_DISCLOSURE_CHANGED");
  const group = await trigger.evaluate((element) => {
    const section = element.closest("section");
    let previous: Element | null = section?.previousElementSibling ?? null;
    while (previous && previous.tagName !== "H2") previous = previous.previousElementSibling;
    return { title: section?.querySelector("h3")?.textContent ?? "", letter: previous?.textContent ?? "" };
  });
  if (catalogText(group.title) !== catalogText(entry.group) || catalogText(group.letter) !== catalogText(entry.letter))
    throw new Error("FUNCTION_CATALOG_GROUP_CHANGED");
  const expectedText = entry.products.length ? entry.texts.join(" ") : contract.contact.label;
  if (catalogText(await panel.innerText()) !== catalogText(expectedText)) throw new Error("FUNCTION_CATALOG_INFORMATION_CHANGED");
  const origin = new URL(page.url()).origin;
  const paths = entry.products.length ? entry.products.flatMap((product) => Array<string>(4).fill(product.path)) : [contract.contact.href];
  const links = await panel.locator("a").evaluateAll((nodes: HTMLAnchorElement[]) => nodes.map((node) => node.href));
  if (JSON.stringify(links) !== JSON.stringify(paths.map((path) => new URL(path, origin + "/").href)))
    throw new Error("FUNCTION_CATALOG_ASSIGNMENTS_CHANGED");
  if ((await panel.locator("img").count()) !== entry.products.length) throw new Error("FUNCTION_CATALOG_IMAGES_MISSING");
  const viewport = await page.evaluate(() => window.innerWidth);
  for (const [index, product] of entry.products.entries()) {
    const image = panel.locator("img").nth(index);
    await image.scrollIntoViewIfNeeded();
    await image.evaluate((node: HTMLImageElement) => node.decode());
    const actual = await image.evaluate((node: HTMLImageElement) => {
      const box = node.getBoundingClientRect();
      return { src: node.currentSrc, width: box.width, height: box.height, naturalWidth: node.naturalWidth, naturalHeight: node.naturalHeight };
    });
    if (images.get(actual.src) !== product.image.sha256 || (await image.getAttribute("alt")) !== product.image.alt)
      throw new Error("FUNCTION_CATALOG_IMAGE_CHANGED");
    const limits = product.image.viewport_limits;
    if (limits) {
      const measured = limits[String(viewport)];
      if (!measured || actual.width > measured[0] + 1 || actual.height > measured[1] + 1)
        throw new Error("FUNCTION_CATALOG_ORIGINAL_DISPLAY_EXCEEDED");
    }
    if (
      actual.naturalWidth !== product.image.width ||
      actual.naturalHeight !== product.image.height ||
      actual.width < 1 ||
      actual.height < 1 ||
      actual.width > actual.naturalWidth + 1 ||
      actual.height > actual.naturalHeight + 1
    )
      throw new Error("FUNCTION_CATALOG_IMAGE_PRESENTATION_FAILED");
  }
  await checkReadableLayout(page);
  const clipped = await panel.evaluate((element) => {
    for (const text of element.querySelectorAll("a, h4")) {
      const range = document.createRange();
      range.selectNodeContents(text);
      const boxes = [...range.getClientRects()].filter((box) => box.width > 0 && box.height > 0);
      for (let parent: Element | null = text; parent; parent = parent.parentElement) {
        const bounds = parent.getBoundingClientRect(),
          style = getComputedStyle(parent);
        if (style.visibility !== "visible" || Number(style.opacity) === 0) return true;
        if (
          boxes.some(
            (box) =>
              (["hidden", "clip"].includes(style.overflowX) && (box.left < bounds.left - 2 || box.right > bounds.right + 2)) ||
              (["hidden", "clip"].includes(style.overflowY) && (box.top < bounds.top - 2 || box.bottom > bounds.bottom + 2)),
          )
        )
          return true;
      }
    }
    return false;
  });
  if (clipped) throw new Error("FUNCTION_CATALOG_TEXT_CLIPPED");
  return panel;
}
