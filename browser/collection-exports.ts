import type { Locator } from "playwright";
import { verifyCollectionDownloads } from "./collection-downloads.js";
import type { FunctionCollectionContract } from "./collection-types.js";

export async function checkCollectionExports(root: Locator, contract: FunctionCollectionContract): Promise<void> {
  const menu = root.locator(".collection-exports");
  const summary = menu.locator("summary");
  await summary.click();
  const layers = contract.layers ?? [];
  const toggles = await Promise.all(
    layers.map(async (layer) => {
      const input = root.locator(`input[data-collection-layer="${layer.id}"]`);
      return { input, members: layer.members, checked: await input.isChecked() };
    }),
  );
  const check = async (): Promise<void> => {
    const members = new Set<string>();
    for (const layer of toggles) {
      if (await layer.input.isChecked()) for (const member of layer.members) members.add(member);
    }
    const includes = (index: number): boolean => !layers.length || members.has(contract.entries[index].id);
    await verifyCollectionDownloads(root, {
      ...contract,
      entries: contract.entries.filter((_, i) => includes(i)),
      export_points: contract.export_points?.filter((_, i) => includes(i)),
    });
  };
  try {
    await check();
    const layer = toggles.find((entry) => entry.members.length);
    if (layer) {
      await layer.input.setChecked(!layer.checked);
      await check();
    }
  } finally {
    for (const layer of toggles) await layer.input.setChecked(layer.checked);
    await summary.click();
  }
}
