import { createHash } from "node:crypto";
import type { Locator } from "playwright";
import type { FunctionCollectionContract } from "./collection-types.js";

function csvRows(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [];
  let cell = "",
    quoted = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text.charAt(i);
    if (ch === '"') {
      if (quoted && text[i + 1] === '"') {
        cell += ch;
        i++;
      } else quoted = !quoted;
    } else if (!quoted && (ch === "," || ch === "\r" || ch === "\n")) {
      row.push(cell);
      cell = "";
      if (ch !== ",") {
        rows.push(row);
        row = [];
        if (ch === "\r" && text[i + 1] === "\n") i++;
      }
    } else cell += ch;
  }
  if (quoted) throw new Error("FUNCTION_COLLECTION_CSV_INVALID");
  return [...rows, [...row, cell]];
}

export async function checkCollectionExports(root: Locator, contract: FunctionCollectionContract): Promise<void> {
  const menu = root.locator(".collection-exports");
  await menu.locator("summary").click();
  const expected = contract.export_points;
  if (!expected || expected.length !== contract.entries.length) throw new Error("FUNCTION_COLLECTION_EXPORT_CONTRACT");
  for (const format of ["geojson", "csv", "gpx", "kml", "wkt"]) {
    const link = menu.locator('a[download$=".' + format + '"]');
    await link.waitFor({ state: "visible" });
    const captured = await link.evaluate(async (node: HTMLAnchorElement, format) => {
      const url = new URL(node.href);
      if (url.protocol !== "blob:" || url.origin !== location.origin) throw new Error("FUNCTION_COLLECTION_EXPORT_ORIGIN");
      const response = await fetch(url);
      if (!response.ok || Number(response.headers.get("content-length")) > 8_388_608) throw new Error("FUNCTION_COLLECTION_EXPORT_SIZE");
      const text = await response.text();
      if (text.length > 8_388_608) throw new Error("FUNCTION_COLLECTION_EXPORT_SIZE");
      const rows: string[][] = [];
      if (format === "kml" || format === "gpx") {
        const doc = new DOMParser().parseFromString(text, "application/xml");
        const kml = format === "kml";
        if (doc.querySelector("parsererror") || doc.documentElement.localName !== format) throw new Error("FUNCTION_COLLECTION_XML_INVALID");
        for (const point of doc.querySelectorAll(kml ? "Placemark" : "wpt")) {
          const field = (key: string): string => point.querySelector(key)?.textContent ?? "";
          const coordinates = kml ? field("coordinates").trim().split(",") : [point.getAttribute("lon") ?? "", point.getAttribute("lat") ?? ""];
          rows.push([
            field("name"),
            field(kml ? "description" : "desc"),
            coordinates[0] ?? "",
            coordinates[1] ?? "",
            kml ? (coordinates[2] ?? "") : field("ele"),
          ]);
        }
      }
      return { text: format === "kml" || format === "gpx" ? "" : text, rows };
    }, format);
    let rows = captured.rows;
    if (format === "geojson") {
      type Feature = { properties: { name: string; description?: string }; geometry: { type: string; coordinates: number[] } };
      const data = JSON.parse(captured.text) as { type: string; features: Feature[] };
      if (data.type !== "FeatureCollection" || !Array.isArray(data.features)) throw new Error("FUNCTION_COLLECTION_GEOJSON_INVALID");
      rows = data.features.map((f, i) => {
        if (f.geometry.type !== "Point" || createHash("sha256").update(f.properties.name).digest("hex") !== expected[i]?.name_sha256)
          throw new Error("FUNCTION_COLLECTION_GEOJSON_INVALID");
        return [contract.entries[i]?.name ?? "", f.properties.description ?? "", ...f.geometry.coordinates.map(String)];
      });
    } else if (format === "csv") {
      const [header, ...records] = csvRows(captured.text);
      if (header?.join() !== "id,name,description,longitude,latitude,elevation") throw new Error("FUNCTION_COLLECTION_CSV_INVALID");
      rows = records.map(([id, ...record], i) => {
        const literal = (s: string): string => (/^'(?=\s*[=+@-]|['\t\r\n])/u.test(s) ? s.slice(1) : s);
        if (literal(id ?? "") !== contract.entries[i]?.id) throw new Error("FUNCTION_COLLECTION_CSV_LOCATION");
        return record.map((v, index) => (index < 2 ? literal(v) : v));
      });
    } else if (format === "wkt") {
      const body = /^GEOMETRYCOLLECTION\s*\((.*)\)$/iu.exec(captured.text)?.[1];
      if (!body) throw new Error("FUNCTION_COLLECTION_WKT_INVALID");
      rows = body.split(/,\s*/u).map((item, i) => {
        const coordinates = /^POINT(?: Z)?\s*\(([^()]+)\)$/iu.exec(item)?.[1]?.trim().split(/\s+/u);
        if (!coordinates) throw new Error("FUNCTION_COLLECTION_WKT_POINT");
        return [contract.entries[i]?.name ?? "", "", ...coordinates];
      });
    }
    if (rows.length !== expected.length) throw new Error("FUNCTION_COLLECTION_EXPORT_COUNT");
    rows.forEach(([name, description, lon, lat, elevation], i) => {
      const entry = contract.entries[i],
        fields = expected[i];
      if (!entry || !fields || name !== entry.name || !lon || !lat || Number(lon) !== entry.longitude || Number(lat) !== entry.latitude)
        throw new Error("FUNCTION_COLLECTION_EXPORT_LOCATION");
      if ((elevation ? Number(elevation) : null) !== fields.elevation) throw new Error("FUNCTION_COLLECTION_EXPORT_ELEVATION");
      if (
        format !== "wkt" &&
        createHash("sha256")
          .update(description ?? "")
          .digest("hex") !== fields.description_sha256
      )
        throw new Error("FUNCTION_COLLECTION_EXPORT_DESCRIPTION");
    });
    const page = root.page();
    const [download] = await Promise.all([page.waitForEvent("download", { timeout: 5000 }), link.click()]);
    if ((await download.failure()) || download.url() !== (await link.getAttribute("href")) || !download.suggestedFilename().endsWith("." + format))
      throw new Error("FUNCTION_COLLECTION_EXPORT_DOWNLOAD");
  }
  if (contract.backup_sha256) {
    const link = menu.locator('a[download$=".umap"]');
    const local = await link.evaluate((node: HTMLAnchorElement) => {
      const url = new URL(node.href);
      return url.protocol === "blob:" && url.origin === location.origin;
    });
    if (!local) throw new Error("FUNCTION_COLLECTION_BACKUP_ORIGIN");
    const page = root.page();
    const [download] = await Promise.all([page.waitForEvent("download", { timeout: 5000 }), link.click()]);
    if (download.url() !== (await link.getAttribute("href")) || !download.suggestedFilename().endsWith(".umap"))
      throw new Error("FUNCTION_COLLECTION_BACKUP_DOWNLOAD");
    const stream = await download.createReadStream();
    const hash = createHash("sha256");
    let size = 0;
    for await (const chunk of stream) {
      if (!Buffer.isBuffer(chunk)) throw new Error("FUNCTION_COLLECTION_BACKUP_CONTENT");
      size += chunk.length;
      if (size > 4 * 1024 * 1024) throw new Error("FUNCTION_COLLECTION_BACKUP_SIZE");
      hash.update(chunk);
    }
    if (hash.digest("hex") !== contract.backup_sha256) throw new Error("FUNCTION_COLLECTION_BACKUP_CONTENT");
  }
  await menu.locator("summary").click();
}
