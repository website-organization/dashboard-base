import type { Locator } from "playwright";
import { record, string } from "./function-values.js";
import type { FunctionCollectionContract } from "./collection-types.js";

type Layer = { id: string; name: string; visible: boolean; members: string[] };

export function validateCollectionLayers(value: unknown, entries: string[]): void {
  if (!Array.isArray(value) || !value.length || value.length > 2048) throw new Error("FUNCTION_COLLECTION_LAYERS");
  const claimed = new Set<string>();
  const ids = new Set<string>();
  for (const item of value as unknown[]) {
    const layer = record(item);
    if (
      Object.keys(layer).sort().join() !== "id,members,name,visible" ||
      !string(layer.id, 80) ||
      !/^[a-zA-Z0-9_-]+$/u.test(layer.id) ||
      ids.has(layer.id) ||
      !string(layer.name, 2000) ||
      typeof layer.visible !== "boolean" ||
      !Array.isArray(layer.members)
    )
      throw new Error("FUNCTION_COLLECTION_LAYER_FIELDS");
    ids.add(layer.id);
    for (const member of layer.members as unknown[]) {
      if (!string(member, 80) || !entries.includes(member) || claimed.has(member)) throw new Error("FUNCTION_COLLECTION_LAYER_MEMBER");
      claimed.add(member);
    }
  }
  if (claimed.size !== entries.length) throw new Error("FUNCTION_COLLECTION_LAYER_COVERAGE");
}

export async function checkCollectionLayers(root: Locator, layers: NonNullable<FunctionCollectionContract["layers"]>): Promise<void> {
  const visible = new Set(layers.filter((layer) => layer.visible).map((layer) => layer.id));
  const verify = async (): Promise<void> => {
    const expected = layers
      .filter((layer) => visible.has(layer.id))
      .flatMap((layer) => layer.members)
      .sort();
    const actual = await root
      .locator("[data-collection-marker]")
      .evaluateAll((nodes) => nodes.map((n) => n.getAttribute("data-collection-marker")).sort());
    if (JSON.stringify(expected) !== JSON.stringify(actual)) throw new Error("FUNCTION_COLLECTION_LAYER_MARKERS");
  };
  if ((await root.locator("input[data-collection-layer]").count()) !== layers.length) throw new Error("FUNCTION_COLLECTION_LAYER_COUNT");
  await verify();
  for (const layer of layers) {
    const box = root.locator(`input[data-collection-layer="${layer.id}"]`);
    if (!(await box.isVisible()) || (await box.isChecked()) !== layer.visible || (await box.locator("..").innerText()).trim() !== layer.name) {
      throw new Error("FUNCTION_COLLECTION_LAYER_STATE");
    }
    const apply = async (state: boolean): Promise<void> => {
      await box.setChecked(state);
      if (state) visible.add(layer.id);
      else visible.delete(layer.id);
      await verify();
    };
    await apply(!layer.visible);
    await apply(layer.visible);
    const zoom = root.locator(`[data-collection-layer-zoom="${layer.id}"]`);
    if ((await zoom.isEnabled()) !== Boolean(layer.members.length)) throw new Error("FUNCTION_COLLECTION_LAYER_ZOOM");
    if (layer.members.length) {
      await zoom.click();
      visible.add(layer.id);
      await verify();
      await apply(layer.visible);
    }
  }
}

export type CollectionLayerContract = Layer;
