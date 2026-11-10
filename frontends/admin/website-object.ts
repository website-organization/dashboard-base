import type { WebsiteInventoryApi } from "./generated/apis/WebsiteInventoryApi";
import { objectDialog } from "./object-dialog";
import { objectFields } from "./object-fields";

export async function websiteDetails(client: WebsiteInventoryApi, slug: string): Promise<void> {
  const content = document.createElement("div");
  content.textContent = "Website wird geladen …";
  const dialog = objectDialog("Website", content);
  try {
    const response = await client.listWebsites({ slug });
    if (!dialog.isConnected) return;
    const record = response.items.find((item) => item.slug === slug);
    if (!record) throw new Error("Website nicht mehr verfügbar.");
    const fields: [string, unknown][] = Object.entries(record);
    content.replaceChildren(objectFields(fields.map(([name, value]) => [name, typeof value === "string" ? value : (JSON.stringify(value) ?? null)])));
  } catch (error) {
    if (dialog.isConnected) content.textContent = "Website konnte nicht geladen werden.";
    throw error;
  }
}
