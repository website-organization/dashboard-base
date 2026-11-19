import type { Locator, Page } from "playwright";
import type { FunctionCatalogContract, FunctionCatalogProof } from "./catalog-types.js";
import { checkCatalogState } from "./catalog-state.js";
import { checkCatalogControls } from "./catalog-controls.js";

export async function executeFunctionCatalog(
  page: Page,
  root: Locator,
  contract: FunctionCatalogContract,
  images: Map<string, string>,
): Promise<FunctionCatalogProof> {
  const destination = page.url(),
    origin = new URL(destination).origin;
  if ((await page.locator(contract.selector).count()) !== 1 || !(await root.isVisible())) throw new Error("FUNCTION_CATALOG_ROOT_MISSING");
  const triggers = await root
    .locator("[data-source-catalog-trigger]")
    .evaluateAll((nodes) => nodes.map((node) => node.getAttribute("data-source-catalog-trigger")));
  if (JSON.stringify(triggers) !== JSON.stringify(contract.entries.map((entry) => entry.id))) throw new Error("FUNCTION_CATALOG_STATES_MISSING");
  const proof: FunctionCatalogProof = {
    id: contract.id,
    case_id: contract.case_id,
    contract_sha256: contract.contract_sha256,
    states: [],
    navigation: [],
    controls: { fragments: "PASSED", selection: "PASSED", print: "PASSED" },
  };
  const targets = new Map<string, string>();
  for (const entry of contract.entries) {
    const panel = await checkCatalogState(page, root, entry, contract, images);
    const trigger = root.locator(`[data-source-catalog-trigger="${entry.id}"]`);
    await trigger.press("Enter");
    await panel.waitFor({ state: "hidden" });
    await trigger.press("Enter");
    await panel.waitFor({ state: "visible" });
    for (const path of entry.products.length ? entry.products.map((product) => product.path) : [contract.contact.href])
      if (!targets.has(path)) targets.set(path, entry.id);
    proof.states.push({
      id: entry.id,
      response_sha256: entry.response_sha256,
      products: entry.products.length,
      checks: { text: "PASSED", images: "PASSED", links: "PASSED", layout: "PASSED", keyboard: "PASSED" },
    });
  }
  proof.controls = await checkCatalogControls(page, root, contract, images);
  for (const [path, state] of targets) {
    if (page.url() !== destination) {
      const response = await page.goto(destination);
      if (response?.status() !== 200 || page.url() !== destination) throw new Error("FUNCTION_CATALOG_RETURN_FAILED");
    }
    const trigger = root.locator(`[data-source-catalog-trigger="${state}"]`);
    const panel = root.locator(`[data-source-catalog="${state}"]`);
    if (!(await panel.isVisible())) await trigger.click();
    const href = new URL(path, origin + "/").href;
    const matching = panel.locator(`a[href="${href}"]`);
    const [response] = await Promise.all([
      page.waitForResponse((response) => response.request().isNavigationRequest() && response.url() === href),
      matching.first().click(),
    ]);
    await page.waitForURL(href);
    if (response.status() !== 200 || !(await page.locator("body").innerText()).trim()) throw new Error("FUNCTION_CATALOG_DETAIL_UNAVAILABLE");
    proof.navigation.push(path);
  }
  const response = await page.goto(destination);
  if (response?.status() !== 200 || page.url() !== destination) throw new Error("FUNCTION_CATALOG_RETURN_FAILED");
  proof.navigation.sort();
  return proof;
}
