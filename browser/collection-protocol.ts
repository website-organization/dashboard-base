import type { FunctionCase } from "./function-types.js";
import type { CollectionBackgroundContract, CollectionEntryContract, FunctionCollectionContract } from "./collection-types.js";
import { digest, record, string } from "./function-values.js";
import { validateCollectionLayers } from "./collection-layers.js";

function entryContract(value: unknown): CollectionEntryContract {
  const entry = record(value);
  if (Object.keys(entry).sort().join() !== "color,id,images,latitude,links,longitude,name,source_sha256,text,tooltips")
    throw new Error("FUNCTION_COLLECTION_ENTRY_FIELDS");
  if (!string(entry.id, 80) || !/^[A-Za-z0-9_-]+$/.test(entry.id) || !digest(entry.source_sha256))
    throw new Error("FUNCTION_COLLECTION_ENTRY_IDENTITY");
  if (!string(entry.name, 2000) || !string(entry.text, 131072, true) || !string(entry.color, 128)) throw new Error("FUNCTION_COLLECTION_ENTRY_TEXT");
  if (typeof entry.latitude !== "number" || !Number.isFinite(entry.latitude) || Math.abs(entry.latitude) > 85)
    throw new Error("FUNCTION_COLLECTION_LATITUDE");
  if (typeof entry.longitude !== "number" || !Number.isFinite(entry.longitude) || Math.abs(entry.longitude) > 180)
    throw new Error("FUNCTION_COLLECTION_LONGITUDE");
  if (!Array.isArray(entry.links) || entry.links.length > 256 || !entry.links.every((value) => string(value, 4096)))
    throw new Error("FUNCTION_COLLECTION_LINKS");
  for (const value of entry.links) {
    const address = new URL(value);
    if (!["http:", "https:", "mailto:", "tel:"].includes(address.protocol) || address.username || address.password)
      throw new Error("FUNCTION_COLLECTION_LINK_PROTOCOL");
  }
  if (!Array.isArray(entry.tooltips) || entry.tooltips.length > 10000 || !entry.tooltips.every((value) => string(value, 2000, true)))
    throw new Error("FUNCTION_COLLECTION_TOOLTIPS");
  if (!Array.isArray(entry.images) || entry.images.length > 128) throw new Error("FUNCTION_COLLECTION_IMAGES");
  for (const value of entry.images) {
    const image = record(value);
    if (Object.keys(image).sort().join() !== "alt,height,sha256,width" || !digest(image.sha256) || !string(image.alt, 8000, true))
      throw new Error("FUNCTION_COLLECTION_IMAGE_FIELDS");
    if (![image.width, image.height].every((size) => typeof size === "number" && Number.isInteger(size) && size > 0 && size <= 16384))
      throw new Error("FUNCTION_COLLECTION_IMAGE_SIZE");
  }
  return entry as unknown as CollectionEntryContract;
}

function backgroundContract(value: unknown): CollectionBackgroundContract {
  const background = record(value);
  if (Object.keys(background).sort().join() !== "id,name,template" || !string(background.id, 80) || !/^[a-f0-9]{20}$/.test(background.id))
    throw new Error("FUNCTION_COLLECTION_BACKGROUND_FIELDS");
  if (!string(background.name, 500) || !string(background.template, 4096)) throw new Error("FUNCTION_COLLECTION_BACKGROUND_DATA");
  const address = new URL(background.template.replace(/\{[a-z]+\}/gu, "0"));
  if (address.protocol !== "https:" || address.username || address.password || address.port || address.hash)
    throw new Error("FUNCTION_COLLECTION_BACKGROUND_ADDRESS");
  if (
    [...address.searchParams.keys()].some((key) =>
      /^(?:apikey|token|accesstoken|key|appid|subscriptionkey|secret|clientsecret|signature)$/iu.test(key.replace(/[-_]/gu, "")),
    )
  )
    throw new Error("FUNCTION_COLLECTION_BACKGROUND_KEY");
  return background as unknown as CollectionBackgroundContract;
}

export function collectionContract(value: unknown): FunctionCollectionContract {
  const contract = record(value);
  const keys = ["backgrounds", "case_id", "contract_sha256", "entries", "id", "language", "selector", "source_sha256", "title"];
  if ("export_points" in contract) keys.push("export_points");
  if ("layers" in contract) keys.push("layers");
  if ("backup_sha256" in contract) {
    if (!digest(contract.backup_sha256) || !("export_points" in contract)) throw new Error("FUNCTION_COLLECTION_BACKUP_CONTRACT");
    keys.push("backup_sha256");
  }
  if (contract.print_policy === 1) keys.push("print_policy");
  if (Object.keys(contract).sort().join() !== keys.sort().join()) throw new Error("FUNCTION_COLLECTION_CONTRACT_FIELDS");
  if (!string(contract.id, 100) || !/^p[0-9]{1,3}:control[0-9]{1,3}$/.test(contract.id)) throw new Error("FUNCTION_COLLECTION_ID");
  if (!string(contract.case_id, 64) || !/^[a-z0-9][a-z0-9_-]{0,63}$/.test(contract.case_id)) throw new Error("FUNCTION_COLLECTION_CASE");
  if (!string(contract.selector, 500) || !/^\[data-source-map-root="source-map-[a-f0-9]{16}"\]$/.test(contract.selector))
    throw new Error("FUNCTION_COLLECTION_SELECTOR");
  if (!digest(contract.source_sha256) || !digest(contract.contract_sha256)) throw new Error("FUNCTION_COLLECTION_IDENTITY");
  if (!string(contract.title, 500) || !string(contract.language, 64) || !/^(de|en|fr|es|ru)(?:-[A-Za-z0-9]+)*$/iu.test(contract.language))
    throw new Error("FUNCTION_COLLECTION_LANGUAGE");
  if (!Array.isArray(contract.entries) || !contract.entries.length || contract.entries.length > 2048) throw new Error("FUNCTION_COLLECTION_ENTRIES");
  if ("export_points" in contract) {
    if (!Array.isArray(contract.export_points) || contract.export_points.length !== contract.entries.length)
      throw new Error("FUNCTION_COLLECTION_EXPORTS");
    for (const point of contract.export_points as unknown[]) {
      const item = record(point);
      if (
        Object.keys(item).sort().join() !== "description_sha256,elevation,name_sha256" ||
        !digest(item.description_sha256) ||
        !digest(item.name_sha256)
      )
        throw new Error("FUNCTION_COLLECTION_EXPORT_FIELDS");
      if (item.elevation !== null && !Number.isFinite(item.elevation)) throw new Error("FUNCTION_COLLECTION_EXPORT_ELEVATION");
    }
  }
  const entries = contract.entries.map(entryContract);
  if ("layers" in contract)
    validateCollectionLayers(
      contract.layers,
      entries.map((entry) => entry.id),
    );
  if (new Set(entries.map((entry) => entry.id)).size !== entries.length) throw new Error("FUNCTION_COLLECTION_ENTRY_DUPLICATE");
  if (!Array.isArray(contract.backgrounds) || !contract.backgrounds.length || contract.backgrounds.length > 40)
    throw new Error("FUNCTION_COLLECTION_BACKGROUNDS");
  const backgrounds = contract.backgrounds.map(backgroundContract);
  if (new Set(backgrounds.map((entry) => entry.id)).size !== backgrounds.length) throw new Error("FUNCTION_COLLECTION_BACKGROUND_DUPLICATE");
  if (backgrounds[0].template !== "https://tile.openstreetmap.org/{z}/{x}/{y}.png") throw new Error("FUNCTION_COLLECTION_PRIMARY_BACKGROUND");
  return contract as unknown as FunctionCollectionContract;
}

export function functionCollections(value: unknown, cases: FunctionCase[]): FunctionCollectionContract[] {
  const steps = cases.flatMap((scenario) => scenario.steps.filter((step) => step.kind === "locations").map((step) => ({ scenario, step })));
  if (!Array.isArray(value) || !value.length || value.length > 8 || value.length !== steps.length) throw new Error("FUNCTION_COLLECTION_PLAN_SCOPE");
  const contracts = value.map(collectionContract);
  if (new Set(contracts.map((entry) => entry.id)).size !== contracts.length) throw new Error("FUNCTION_COLLECTION_PLAN_DUPLICATE");
  for (const contract of contracts) {
    if (!steps.some(({ scenario, step }) => contract.id === step.value && contract.case_id === scenario.id && contract.selector === step.selector))
      throw new Error("FUNCTION_COLLECTION_PLAN_BINDING");
  }
  return contracts;
}
