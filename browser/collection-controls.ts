import type { Locator, Page } from "playwright";
import type { FunctionCollectionContract, FunctionCollectionProof } from "./collection-types.js";
import { collectionGeometry, collectionPoint } from "./collection-geometry.js";
import { checkCollectionExports } from "./collection-exports.js";
import { checkCollectionPrint } from "./collection-print.js";
import type { CollectionSession } from "./collection-session.js";

export async function checkCollectionControls(
  page: Page,
  root: Locator,
  contract: FunctionCollectionContract,
  session: CollectionSession,
): Promise<FunctionCollectionProof["controls"]> {
  const canvas = root.locator(".collection-canvas");
  const before = collectionPoint(await collectionGeometry(root), 0, 0).zoom;
  await root.locator(".leaflet-control-zoom-in").click();
  if (collectionPoint(await collectionGeometry(root), 0, 0).zoom !== before + 1) throw new Error("FUNCTION_COLLECTION_ZOOM_FAILED");
  await root.locator(".leaflet-control-zoom-out").click();
  if (collectionPoint(await collectionGeometry(root), 0, 0).zoom !== before) throw new Error("FUNCTION_COLLECTION_ZOOM_FAILED");
  const filter = root.locator('.collection-layout > details input[type="search"]');
  await filter.fill("__no_original_location__");
  if (await root.locator(".collection-location-list li:visible").count()) throw new Error("FUNCTION_COLLECTION_FILTER_FAILED");
  await filter.fill("");
  if ((await root.locator(".collection-location-list li:visible").count()) !== contract.entries.length)
    throw new Error("FUNCTION_COLLECTION_FILTER_RESET_FAILED");
  await root.locator('[data-collection-action="show-all"]').click();
  const all = await collectionGeometry(root);
  for (const entry of contract.entries) {
    const point = collectionPoint(all, entry.latitude, entry.longitude),
      bounds = all.bounds;
    if (point.x < bounds.left || point.x > bounds.right || point.y < bounds.top || point.y > bounds.bottom)
      throw new Error("FUNCTION_COLLECTION_BOUNDS_FAILED");
  }
  await root.locator('[data-collection-action="fullscreen"]').click();
  await page.waitForFunction((selector) => document.fullscreenElement === document.querySelector(selector), contract.selector);
  await root.locator('[data-collection-action="fullscreen"]').click();
  await page.waitForFunction(() => !document.fullscreenElement);
  await page.context().grantPermissions(["geolocation"], { origin: new URL(page.url()).origin });
  await page.context().setGeolocation({ latitude: 50.8278, longitude: 12.9214 });
  await root.locator('[data-collection-action="locate"]').click();
  await page.waitForFunction((selector) => !document.querySelector(selector + " .collection-status")?.textContent, contract.selector);
  const located = await collectionGeometry(root),
    point = collectionPoint(located, 50.8278, 12.9214);
  if (
    Math.abs(point.x - (located.bounds.left + located.bounds.right) / 2) > 3 ||
    Math.abs(point.y - (located.bounds.top + located.bounds.bottom) / 2) > 3
  )
    throw new Error("FUNCTION_COLLECTION_LOCATION_FAILED");
  await root.locator('[data-collection-action="measure"]').click();
  await canvas.scrollIntoViewIfNeeded();
  await canvas.click({ position: { x: 70, y: 70 } });
  await canvas.click({ position: { x: 200, y: 140 } });
  const measured = await root.locator(".collection-status").innerText();
  if (!/\d/u.test(measured) || !(await root.locator("path.leaflet-interactive").count())) throw new Error("FUNCTION_COLLECTION_MEASUREMENT_FAILED");
  await root.locator('[data-collection-action="clear-measurement"]').click();
  if (await root.locator(".collection-status").innerText()) throw new Error("FUNCTION_COLLECTION_MEASUREMENT_CLEAR_FAILED");
  await root.locator('[data-collection-action="measure"]').click();
  const search = root.locator('.collection-search input[type="search"]');
  await search.fill("Berlin");
  await root.locator('.collection-search button[type="submit"]').click();
  const result = root.locator(".collection-search-results button").first();
  await result.waitFor({ state: "visible" });
  if (!/Berlin/u.test(await result.innerText())) throw new Error("FUNCTION_COLLECTION_SEARCH_FAILED");
  await result.click();
  const found = await collectionGeometry(root),
    observed = session.searchResult;
  if (!observed) throw new Error("FUNCTION_COLLECTION_SEARCH_RESULT_UNOBSERVED");
  let expected = collectionPoint(found, observed.latitude, observed.longitude);
  if (observed.extent) {
    const [west, north, east, south] = observed.extent;
    const a = collectionPoint(found, north, west),
      b = collectionPoint(found, south, east);
    expected = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, zoom: a.zoom };
  }
  const centerX = (found.bounds.left + found.bounds.right) / 2,
    centerY = (found.bounds.top + found.bounds.bottom) / 2;
  if (Math.abs(expected.x - centerX) > 3 || Math.abs(expected.y - centerY) > 3) throw new Error("FUNCTION_COLLECTION_SEARCH_DESTINATION_FAILED");
  if (contract.export_points) await checkCollectionExports(root, contract);
  if (contract.print_policy) await checkCollectionPrint(page, root, contract, session);
  return {
    ...(contract.backup_sha256 ? { map_backup: "PASSED" as const } : {}),
    ...(contract.export_points ? { data_exports: "PASSED" as const } : {}),
    ...(contract.print_policy ? { print: "PASSED" as const } : {}),
    activation: "PASSED",
    zoom: "PASSED",
    bounds: "PASSED",
    filter: "PASSED",
    fullscreen: "PASSED",
    search: "PASSED",
    location: "PASSED",
    measurement: "PASSED",
  };
}
