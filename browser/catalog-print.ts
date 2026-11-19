import type { Locator, Page } from "playwright";
import type { FunctionCatalogContract } from "./catalog-types.js";
import { catalogText } from "./catalog-state.js";
import { checkReadableLayout } from "./layout.js";

export async function checkCatalogPrint(page: Page, root: Locator, contract: FunctionCatalogContract, images: Map<string, string>): Promise<void> {
  try {
    await page.emulateMedia({ media: "print" });
    const print = root.locator(".catalog-print-only");
    await print.waitFor({ state: "visible" });
    if (await root.locator(".catalog-screen").isVisible()) throw new Error("FUNCTION_CATALOG_PRINT_SCREEN_VISIBLE");
    const rows = print.locator(".catalog-group li");
    if ((await rows.count()) !== contract.entries.length) throw new Error("FUNCTION_CATALOG_PRINT_ASSIGNMENTS_MISSING");
    const origin = new URL(page.url()).origin;
    for (const [index, entry] of contract.entries.entries()) {
      const row = rows.nth(index);
      const titles = entry.products.length ? entry.products.map((product) => product.title) : [contract.contact.label];
      if (catalogText(await row.innerText()) !== catalogText(entry.label + " · " + titles.join(", ")))
        throw new Error("FUNCTION_CATALOG_PRINT_INFORMATION_CHANGED");
      const paths = entry.products.length ? entry.products.map((product) => product.path) : [contract.contact.href];
      const links = await row.locator("a").evaluateAll((nodes: HTMLAnchorElement[]) => nodes.map((node) => node.href));
      if (JSON.stringify(links) !== JSON.stringify(paths.map((path) => new URL(path, origin + "/").href)))
        throw new Error("FUNCTION_CATALOG_PRINT_TARGETS_CHANGED");
    }
    const products = [...new Map(contract.entries.flatMap((entry) => entry.products).map((product) => [JSON.stringify(product), product])).values()];
    const cards = print.locator(".catalog-product");
    if ((await cards.count()) !== products.length) throw new Error("FUNCTION_CATALOG_PRINT_PRODUCTS_MISSING");
    for (const [index, product] of products.entries()) {
      const card = cards.nth(index);
      if (catalogText(await card.innerText()) !== catalogText([product.title, product.description, product.action].join(" ")))
        throw new Error("FUNCTION_CATALOG_PRINT_PRODUCT_CHANGED");
      const image = card.locator("img");
      await image.evaluate((node: HTMLImageElement) => {
        node.loading = "eager";
        return node.decode();
      });
      const actual = await image.evaluate((node: HTMLImageElement) => {
        const bounds = node.getBoundingClientRect();
        return { src: node.currentSrc, width: node.naturalWidth, height: node.naturalHeight, shown: bounds.width > 0 && bounds.height > 0 };
      });
      if (
        !actual.shown ||
        images.get(actual.src) !== product.image.sha256 ||
        actual.width !== product.image.width ||
        actual.height !== product.image.height ||
        (await image.getAttribute("alt")) !== product.image.alt
      )
        throw new Error("FUNCTION_CATALOG_PRINT_IMAGE_CHANGED");
    }
    await checkReadableLayout(page);
  } finally {
    await page.emulateMedia({ media: "screen" });
  }
}
