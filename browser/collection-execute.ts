import type { Locator, Page } from "playwright";
import type { FunctionCollectionContract, FunctionCollectionProof } from "./collection-types.js";
import { collectionText, checkCollectionState } from "./collection-state.js";
import { checkCollectionControls } from "./collection-controls.js";
import { checkCollectionLanguage } from "./collection-language.js";
import { checkCollectionLayers } from "./collection-layers.js";
import { collectionGeometry } from "./collection-geometry.js";
import { CollectionSession, collectionTilePattern } from "./collection-session.js";
import type { FunctionTourRunner } from "./function-cases.js";
import type { SourceFunctionView } from "./function-proof.js";
import { CollectionFailure, collectionStep } from "./collection-failure.js";

export function collectionRunner(
  page: Page,
  caseId: string,
  contracts: FunctionCollectionContract[] | undefined,
  view: Pick<SourceFunctionView, "collections" | "collection_failures">,
  images: Map<string, string>,
  session: CollectionSession,
): FunctionTourRunner {
  return async (target, identifier) => {
    const contract = contracts?.find((entry) => entry.id === identifier && entry.case_id === caseId);
    if (!contract || !view.collections) throw new Error("FUNCTION_COLLECTION_SCOPE_MISSING");
    try {
      view.collections.push(await executeFunctionCollection(page, target, contract, images, session));
    } catch (error) {
      if (error instanceof CollectionFailure)
        view.collection_failures?.push({
          id: contract.id,
          case_id: caseId,
          contract_sha256: contract.contract_sha256,
          stage: error.stage,
          subject_id: error.subjectId,
          error: error.message,
        });
      throw error;
    }
  };
}

export async function executeFunctionCollection(
  page: Page,
  root: Locator,
  contract: FunctionCollectionContract,
  images: Map<string, string>,
  session: CollectionSession,
): Promise<FunctionCollectionProof> {
  if ((await page.locator(contract.selector).count()) !== 1 || !(await root.isVisible())) throw new Error("FUNCTION_COLLECTION_ROOT_MISSING");
  if (collectionText(await root.locator(":scope > h2").innerText()) !== collectionText(contract.title))
    throw new Error("FUNCTION_COLLECTION_TITLE_CHANGED");
  const ids = await root
    .locator("[data-collection-location]")
    .evaluateAll((nodes) => nodes.map((node) => node.getAttribute("data-collection-location")));
  if (JSON.stringify(ids) !== JSON.stringify(contract.entries.map((entry) => entry.id))) throw new Error("FUNCTION_COLLECTION_LOCATIONS_MISSING");
  if ((await root.locator(".collection-canvas").isVisible()) || (await root.locator("img.leaflet-tile").count()))
    throw new Error("FUNCTION_COLLECTION_ACTIVATION_MISSING");
  await collectionStep("controls", "", () => checkCollectionLanguage(root, contract.language));
  session.activate(contract.id);
  await root.locator('[data-collection-action="load"]').click();
  await collectionStep("backgrounds", contract.backgrounds[0].id, () => collectionGeometry(root));
  const layers = contract.layers;
  if (layers) await collectionStep("controls", "", () => checkCollectionLayers(root, layers));
  const entries: FunctionCollectionProof["entries"] = [];
  for (const entry of contract.entries) {
    await collectionStep("locations", entry.id, () => checkCollectionState(page, root, entry, images));
    entries.push({
      id: entry.id,
      source_sha256: entry.source_sha256,
      images: entry.images.length,
      checks: { text: "PASSED", images: "PASSED", links: "PASSED", layout: "PASSED", keyboard: "PASSED", marker: "PASSED" },
    });
  }
  const controls = await collectionStep("controls", "", () => checkCollectionControls(page, root, contract, session));
  if (layers) controls.layers = "PASSED";
  const select = root.locator(".collection-toolbar > label select"),
    options = await select.locator("option").allTextContents();
  if (JSON.stringify(options) !== JSON.stringify(contract.backgrounds.map((entry) => entry.name)))
    throw new Error("FUNCTION_COLLECTION_BACKGROUNDS_CHANGED");
  const backgrounds: FunctionCollectionProof["backgrounds"] = [];
  for (const [index, background] of contract.backgrounds.entries()) {
    await collectionStep("backgrounds", background.id, async () => {
      await select.selectOption(String(index));
      const geometry = await collectionGeometry(root),
        pattern = collectionTilePattern(background.template);
      const tiles = geometry.tiles.filter((tile) => pattern.test(tile.url));
      const hash = tiles.map((tile) => session.images.get(tile.url)).find(Boolean);
      if (
        !tiles.length ||
        !hash ||
        !(await root.locator(".collection-credits").isVisible()) ||
        !collectionText(await root.locator(".collection-credits").innerText())
      )
        throw new Error("FUNCTION_COLLECTION_BACKGROUND_UNVERIFIED");
      backgrounds.push({ id: background.id, tile_sha256: hash });
    });
  }
  await select.selectOption("0");
  await collectionGeometry(root);
  return { id: contract.id, case_id: contract.case_id, contract_sha256: contract.contract_sha256, entries, controls, backgrounds };
}
