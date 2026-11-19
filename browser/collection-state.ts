import type { Locator, Page } from "playwright";
import type { CollectionEntryContract } from "./collection-types.js";
import { verifyCollectionMarker } from "./collection-geometry.js";
import { checkReadableLayout } from "./layout.js";

export const collectionText = (value: string): string => value.normalize("NFKC").replace(/\s+/gu, " ").trim();

export async function checkCollectionState(page: Page, root: Locator, entry: CollectionEntryContract, images: Map<string, string>): Promise<void> {
  const disclosure = root.locator(".collection-layout > details");
  if (!(await disclosure.getAttribute("open")) && !(await disclosure.evaluate((node) => (node as HTMLDetailsElement).open))) {
    await disclosure.locator("summary").click();
  }
  const trigger = root.locator(`[data-collection-location="${entry.id}"]`);
  if ((await trigger.count()) !== 1 || collectionText(await trigger.innerText()) !== collectionText(entry.name))
    throw new Error("FUNCTION_COLLECTION_TRIGGER_CHANGED");
  await trigger.focus();
  await trigger.press("Enter");
  const detail = root.locator(`[data-collection-detail="${entry.id}"]`);
  await detail.waitFor({ state: "visible" });
  if (collectionText(await detail.locator(".collection-detail-heading h3").innerText()) !== collectionText(entry.name))
    throw new Error("FUNCTION_COLLECTION_NAME_CHANGED");
  if (collectionText(await detail.locator(".collection-detail-content").innerText()) !== collectionText(entry.text))
    throw new Error("FUNCTION_COLLECTION_INFORMATION_CHANGED");
  const links = await detail.locator(".collection-detail-content a").evaluateAll((nodes: HTMLAnchorElement[]) => nodes.map((node) => node.href));
  if (JSON.stringify(links) !== JSON.stringify(entry.links.map((value) => new URL(value).href))) throw new Error("FUNCTION_COLLECTION_LINKS_CHANGED");
  const titles = await detail.locator(".collection-detail-content [title]").evaluateAll((nodes) => nodes.map((node) => node.getAttribute("title")));
  if (JSON.stringify(titles) !== JSON.stringify(entry.tooltips)) throw new Error("FUNCTION_COLLECTION_TOOLTIPS_CHANGED");
  const directions = new URL("https://www.google.com/maps/dir/");
  directions.searchParams.set("api", "1");
  directions.searchParams.set("destination", String(entry.latitude) + "," + String(entry.longitude));
  if ((await detail.locator('[data-collection-action="directions"]').getAttribute("href")) !== directions.href)
    throw new Error("FUNCTION_COLLECTION_DIRECTIONS_CHANGED");
  const pictures = detail.locator("img");
  if ((await pictures.count()) !== entry.images.length) throw new Error("FUNCTION_COLLECTION_IMAGES_MISSING");
  for (const [index, expected] of entry.images.entries()) {
    const image = pictures.nth(index);
    await image.scrollIntoViewIfNeeded();
    await image.evaluate((node: HTMLImageElement) => node.decode());
    const actual = await image.evaluate((node: HTMLImageElement) => ({
      src: node.currentSrc,
      width: node.width,
      height: node.height,
      naturalWidth: node.naturalWidth,
      naturalHeight: node.naturalHeight,
      alt: node.alt,
    }));
    if (
      images.get(actual.src) !== expected.sha256 ||
      actual.alt !== expected.alt ||
      actual.naturalWidth !== expected.width ||
      actual.naturalHeight !== expected.height ||
      actual.width < 1 ||
      actual.height < 1 ||
      actual.width > expected.width + 1 ||
      actual.height > expected.height + 1
    )
      throw new Error("FUNCTION_COLLECTION_IMAGE_CHANGED");
  }
  await verifyCollectionMarker(root, entry.id, entry.latitude, entry.longitude, entry.color);
  await checkReadableLayout(page);
  await detail.locator('[data-collection-action="close"]').click();
  await detail.waitFor({ state: "hidden" });
  if (!(await trigger.evaluate((node) => document.activeElement === node))) throw new Error("FUNCTION_COLLECTION_FOCUS_RETURN_FAILED");
  await root.locator(`[data-collection-marker="${entry.id}"]`).click();
  await detail.waitFor({ state: "visible" });
  await detail.locator('[data-collection-action="close"]').click();
}
