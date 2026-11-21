import { digest, record, string } from "./function-values.js";
import type { OriginalCatalogTarget } from "./original-catalog-types.js";

export function catalogBody(target: OriginalCatalogTarget): string {
  return `<msg kat_id="${target.category}" lang="${target.language}"/>`;
}

export function originalCatalogTargets(value: unknown, address: string): OriginalCatalogTarget[] {
  if (!Array.isArray(value) || !value.length || value.length > 64) throw new Error("ORIGINAL_CATALOG_TARGETS");
  const ids = new Set<string>();
  for (const item of value) {
    const target = record(item);
    if (Object.keys(target).sort().join() !== "category,id,language,response_sha256,trigger,url") throw new Error("ORIGINAL_CATALOG_TARGET_FIELDS");
    if (typeof target.category !== "number" || !Number.isSafeInteger(target.category) || target.category < 1 || target.category > 999999)
      throw new Error("ORIGINAL_CATALOG_CATEGORY");
    if (!string(target.language, 8) || !/^[a-z]{2,8}$/u.test(target.language)) throw new Error("ORIGINAL_CATALOG_LANGUAGE");
    if (target.id !== `catalog-${target.language}-${target.category}` || ids.has(target.id)) throw new Error("ORIGINAL_CATALOG_ID");
    ids.add(target.id);
    if (target.trigger !== `javascript:anw(${target.category},'${target.language}')` || !digest(target.response_sha256))
      throw new Error("ORIGINAL_CATALOG_CONTRACT");
    if (!string(target.url, 4096)) throw new Error("ORIGINAL_CATALOG_ADDRESS");
    const url = new URL(target.url);
    if (
      url.origin !== new URL(address).origin ||
      url.username ||
      url.password ||
      url.hash ||
      url.search ||
      !url.pathname.endsWith("/anwendungen-produkte.asp")
    )
      throw new Error("ORIGINAL_CATALOG_ADDRESS");
  }
  return value as OriginalCatalogTarget[];
}
