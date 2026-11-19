import { setTimeout } from "node:timers/promises";
import type { Locator } from "playwright";

export interface CollectionViewGeometry {
  bounds: { left: number; top: number; right: number; bottom: number };
  tiles: { url: string; left: number; top: number; width: number; height: number }[];
}

export async function collectionGeometry(root: Locator): Promise<CollectionViewGeometry> {
  await root.locator(".collection-canvas").waitFor({ state: "visible" });
  let previous = "",
    stable = 0;
  for (let attempt = 0; attempt < 100; attempt++) {
    const value = await root.evaluate((node) => {
      const canvas = node.querySelector<HTMLElement>(".collection-canvas");
      if (!canvas || canvas.classList.contains("leaflet-zoom-anim")) return null;
      const bounds = canvas.getBoundingClientRect();
      const images = [...canvas.querySelectorAll<HTMLImageElement>("img.leaflet-tile")];
      if (!images.length || images.some((image) => !image.complete || !image.naturalWidth)) return null;
      return {
        bounds: { left: bounds.left, top: bounds.top, right: bounds.right, bottom: bounds.bottom },
        tiles: images.map((image) => {
          const rect = image.getBoundingClientRect();
          return { url: image.src, left: rect.left, top: rect.top, width: rect.width, height: rect.height };
        }),
      };
    });
    const serialized = JSON.stringify(value);
    stable = value && previous === serialized ? stable + 1 : 0;
    if (value && stable >= 3) return value;
    previous = serialized;
    await setTimeout(100);
  }
  throw new Error("FUNCTION_COLLECTION_TILES_UNSTABLE");
}

export function collectionPoint(geometry: CollectionViewGeometry, latitude: number, longitude: number): { x: number; y: number; zoom: number } {
  const tile = geometry.tiles.find((entry) => /^https:\/\/tile\.openstreetmap\.org\/[0-9]+\/[0-9]+\/[0-9]+\.png$/u.test(entry.url));
  if (!tile) throw new Error("FUNCTION_COLLECTION_GEOGRAPHY_UNVERIFIED");
  const parts = new URL(tile.url).pathname
    .split("/")
    .slice(1)
    .map((value) => Number.parseInt(value, 10));
  const [zoom, column, row] = parts;
  const world = 256 * 2 ** zoom;
  if (Math.abs(tile.width - 256) > 1 || Math.abs(tile.height - 256) > 1) throw new Error("FUNCTION_COLLECTION_TILE_SCALE_CHANGED");
  const sine = Math.sin((latitude * Math.PI) / 180);
  let x = tile.left + ((longitude + 180) / 360) * world - column * 256;
  const y = tile.top + (0.5 - Math.log((1 + sine) / (1 - sine)) / (4 * Math.PI)) * world - row * 256;
  const center = (geometry.bounds.left + geometry.bounds.right) / 2;
  x += Math.round((center - x) / world) * world;
  return { x, y, zoom };
}

export async function verifyCollectionMarker(root: Locator, identifier: string, latitude: number, longitude: number, color: string): Promise<void> {
  const geometry = await collectionGeometry(root),
    expected = collectionPoint(geometry, latitude, longitude);
  const marker = root.locator(`[data-collection-marker="${identifier}"]`),
    bounds = await marker.boundingBox();
  if (!bounds || Math.abs(bounds.x + bounds.width / 2 - expected.x) > 2 || Math.abs(bounds.y + bounds.height / 2 - expected.y) > 2) {
    throw new Error("FUNCTION_COLLECTION_MARKER_COORDINATES_CHANGED");
  }
  const colors = await marker.evaluate((node, value) => {
    const reference = document.createElement("span");
    reference.style.backgroundColor = value;
    document.body.append(reference);
    const expected = getComputedStyle(reference).backgroundColor;
    reference.remove();
    return [expected, getComputedStyle(node.querySelector(".collection-marker-point") ?? node).backgroundColor];
  }, color);
  if (colors[0] !== colors[1]) throw new Error("FUNCTION_COLLECTION_MARKER_COLOR_CHANGED");
}
