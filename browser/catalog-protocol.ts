import type { FunctionCase } from "./function-types.js";
import type { CatalogEntryContract, CatalogProductContract, FunctionCatalogContract } from "./catalog-types.js";
import { digest, functionPath, record, string } from "./function-values.js";

function productContract(value: unknown): CatalogProductContract {
  const product = record(value);
  if (Object.keys(product).sort().join() !== "action,description,image,path,title") throw new Error("FUNCTION_CATALOG_PRODUCT_FIELDS");
  if (![product.title, product.description, product.action].every((text) => string(text, 8000)) || !functionPath(product.path))
    throw new Error("FUNCTION_CATALOG_PRODUCT_DATA");
  const image = record(product.image);
  const fields = Object.keys(image).sort().join();
  const supported = ["alt,height,sha256,width", "alt,height,sha256,viewport_limits,width"];
  if (!supported.includes(fields) || !digest(image.sha256) || !string(image.alt, 8000, true)) throw new Error("FUNCTION_CATALOG_IMAGE_FIELDS");
  if ("viewport_limits" in image) {
    const limits = record(image.viewport_limits);
    const validSize = (n: unknown): boolean => typeof n === "number" && Number.isSafeInteger(n) && n > 0 && n <= 100000;
    const validPair = (pair: unknown): boolean => Array.isArray(pair) && pair.length === 2 && pair.every(validSize);
    if (Object.keys(limits).sort().join() !== "1440,390" || !Object.values(limits).every(validPair))
      throw new Error("FUNCTION_CATALOG_DISPLAY_LIMITS");
  }
  if (![image.width, image.height].every((size) => typeof size === "number" && Number.isSafeInteger(size) && size > 0 && size <= 40000))
    throw new Error("FUNCTION_CATALOG_IMAGE_SIZE");
  return product as unknown as CatalogProductContract;
}

function entryContract(value: unknown): CatalogEntryContract {
  const entry = record(value);
  if (Object.keys(entry).sort().join() !== "anchors,group,id,label,letter,products,response_sha256,texts")
    throw new Error("FUNCTION_CATALOG_ENTRY_FIELDS");
  const anchors = record(entry.anchors);
  if (
    Object.keys(anchors).sort().join() !== "panel,trigger" ||
    ![anchors.trigger, anchors.panel].every(
      (value) =>
        value === null ||
        (string(value, 128) &&
          !/\s/u.test(value) &&
          ![...value].some((character) => character.charCodeAt(0) < 32 || character.charCodeAt(0) === 127)),
    )
  )
    throw new Error("FUNCTION_CATALOG_ANCHORS");
  if (!string(entry.id, 128) || !/^catalog-[a-z]{2,8}-[1-9][0-9]{0,5}$/.test(entry.id) || !digest(entry.response_sha256))
    throw new Error("FUNCTION_CATALOG_ENTRY_IDENTITY");
  if (![entry.label, entry.letter, entry.group].every((text) => string(text, 8000))) throw new Error("FUNCTION_CATALOG_ENTRY_LABEL");
  if (!Array.isArray(entry.texts) || entry.texts.length > 1024 || !entry.texts.every((text): text is string => string(text, 8000, true)))
    throw new Error("FUNCTION_CATALOG_ENTRY_TEXTS");
  if (!Array.isArray(entry.products) || entry.products.length > 32) throw new Error("FUNCTION_CATALOG_PRODUCT_LIMIT");
  entry.products.map(productContract);
  return entry as unknown as CatalogEntryContract;
}

export function catalogContract(value: unknown): FunctionCatalogContract {
  const contract = record(value);
  if (Object.keys(contract).sort().join() !== "case_id,contact,contract_sha256,entries,id,selector,source_sha256")
    throw new Error("FUNCTION_CATALOG_CONTRACT_FIELDS");
  if (!string(contract.id, 100) || !/^p[0-9]{1,3}:catalog0$/.test(contract.id)) throw new Error("FUNCTION_CATALOG_ID");
  if (!string(contract.case_id, 64) || !/^[a-z0-9][a-z0-9_-]{0,63}$/.test(contract.case_id)) throw new Error("FUNCTION_CATALOG_CASE");
  if (!string(contract.selector, 500) || !/^\[data-source-catalog-root="source-catalog-[a-f0-9]{16}"\]$/.test(contract.selector))
    throw new Error("FUNCTION_CATALOG_SELECTOR");
  if (!digest(contract.source_sha256) || !digest(contract.contract_sha256)) throw new Error("FUNCTION_CATALOG_IDENTITY");
  const contact = record(contract.contact);
  if (Object.keys(contact).sort().join() !== "href,label" || !functionPath(contact.href) || !string(contact.label, 8000))
    throw new Error("FUNCTION_CATALOG_CONTACT");
  if (!Array.isArray(contract.entries) || contract.entries.length < 1 || contract.entries.length > 64)
    throw new Error("FUNCTION_CATALOG_STATE_LIMIT");
  const entries = contract.entries.map(entryContract);
  if (new Set(entries.map((entry) => entry.id)).size !== entries.length) throw new Error("FUNCTION_CATALOG_STATE_DUPLICATE");
  const anchors = entries.flatMap((entry) => [entry.anchors.trigger, entry.anchors.panel]).filter((value) => value !== null);
  if (new Set(anchors).size !== anchors.length) throw new Error("FUNCTION_CATALOG_ANCHOR_DUPLICATE");
  return contract as unknown as FunctionCatalogContract;
}

export function functionCatalogs(value: unknown, cases: FunctionCase[]): FunctionCatalogContract[] {
  const steps = cases.flatMap((scenario) => scenario.steps.filter((step) => step.kind === "catalog").map((step) => ({ scenario, step })));
  if (!Array.isArray(value) || value.length !== 1 || steps.length !== 1) throw new Error("FUNCTION_CATALOG_PLAN_SCOPE");
  const contract = catalogContract(value[0]);
  const { scenario, step } = steps[0];
  if (contract.id !== step.value || contract.case_id !== scenario.id || contract.selector !== step.selector)
    throw new Error("FUNCTION_CATALOG_PLAN_BINDING");
  return [contract];
}
