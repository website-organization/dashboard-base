import { record } from "./function-values.js";

export interface BookletTarget {
  page: number;
  kind: string;
  point: [number, number];
  urls: string[];
}

export function bookletTargets(value: unknown, count: number): BookletTarget[] {
  if (!Array.isArray(value) || value.length > 2048) throw new Error("ORIGINAL_BOOKLET_TARGETS");
  return value.map((entry: unknown) => {
    const row = record(entry);
    if (Object.keys(row).sort().join() !== "kind,page,point,urls") throw new Error("ORIGINAL_BOOKLET_TARGET");
    if (typeof row.page !== "number" || !Number.isSafeInteger(row.page) || row.page < 1 || row.page > count) throw new Error("ORIGINAL_BOOKLET_PAGE");
    if (row.kind !== "PHOTO" && row.kind !== "LINK") throw new Error("ORIGINAL_BOOKLET_TARGET_KIND");
    if (!Array.isArray(row.point) || row.point.length !== 2 || !row.point.every((v: unknown) => typeof v === "number" && v >= 0 && v <= 1))
      throw new Error("ORIGINAL_BOOKLET_POINT");
    if (!Array.isArray(row.urls) || !row.urls.length || row.urls.length > 256) throw new Error("ORIGINAL_BOOKLET_URLS");
    for (const value of row.urls) {
      if (typeof value !== "string" || value.length > 4096) throw new Error("ORIGINAL_BOOKLET_URL");
      const url = new URL(value);
      if (!["mailto:", "https:", "http:"].includes(url.protocol) || url.username || url.password) throw new Error("ORIGINAL_BOOKLET_URL");
    }
    return row as unknown as BookletTarget;
  });
}
