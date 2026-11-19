import type { Locator, Page } from "playwright";
import type { FunctionCatalogContract, FunctionCatalogProof } from "./catalog-types.js";
import { checkCatalogPrint } from "./catalog-print.js";

export async function checkCatalogControls(
  page: Page,
  root: Locator,
  contract: FunctionCatalogContract,
  images: Map<string, string>,
): Promise<FunctionCatalogProof["controls"]> {
  const destination = page.url();
  const targets = contract.entries.flatMap((entry) =>
    [entry.anchors.trigger, entry.anchors.panel].filter((identifier) => identifier !== null).map((identifier) => ({ identifier, entry })),
  );
  const selected = targets.length ? [targets[0], targets[targets.length - 1]] : [];
  for (const [index, target] of selected.entries()) {
    const address = new URL(destination);
    address.hash = target.identifier;
    await page.goto(address.href);
    if (index === 0) {
      const response = await page.reload();
      if (response?.status() !== 200) throw new Error("FUNCTION_CATALOG_FRAGMENT_RELOAD_FAILED");
    }
    const panel = root.locator(`[data-source-catalog="${target.entry.id}"]`);
    await panel.waitFor({ state: "visible" });
    if ((await root.locator("details[open]").count()) !== 1) throw new Error("FUNCTION_CATALOG_FRAGMENT_SELECTION_FAILED");
  }
  const choices = contract.entries.slice(0, 3).map((entry) => entry.id);
  await root.evaluate((element, entries) => {
    for (const details of element.querySelectorAll<HTMLDetailsElement>("details")) details.open = false;
    for (let index = 0; index < 17; index++) {
      const summary = element.querySelector<HTMLElement>(`[data-source-catalog-trigger="${entries[index % entries.length]}"]`);
      if (!summary) throw new Error("FUNCTION_CATALOG_RAPID_TRIGGER_MISSING");
      summary.click();
    }
  }, choices);
  await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  const opened = await root.locator("details[open] [data-source-catalog-trigger]").getAttribute("data-source-catalog-trigger");
  if ((await root.locator("details[open]").count()) !== 1 || opened !== choices[16 % choices.length])
    throw new Error("FUNCTION_CATALOG_RAPID_SELECTION_FAILED");
  await checkCatalogPrint(page, root, contract, images);
  await page.goto(destination);
  const response = await page.reload();
  if (response?.status() !== 200 || page.url() !== destination) throw new Error("FUNCTION_CATALOG_CONTROL_RETURN_FAILED");
  return { fragments: "PASSED", selection: "PASSED", print: "PASSED" };
}
