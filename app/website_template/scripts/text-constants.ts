import { lstatSync, readFileSync } from "node:fs";
import { relative, resolve, sep } from "node:path";
import type { Plugin } from "vite";

function ownConstant(root: string, path: string): unknown {
  if (lstatSync(root).isSymbolicLink()) throw new Error("Website-Verzeichnis darf kein Symlink sein");
  const target = resolve(root, path);
  const name = relative(root, target);
  if (!/^source-texts\/page-\d+\/text-\d+(?:-part-\d+)?\.json$/.test(name.split(sep).join("/"))) {
    throw new Error("Textkonstante liegt außerhalb ihrer eigenen Website");
  }
  let current = root;
  for (const part of name.split(sep)) {
    current = resolve(current, part);
    if (lstatSync(current).isSymbolicLink()) throw new Error("Textkonstanten dürfen keine Symlinks enthalten");
  }
  const metadata = lstatSync(target);
  if (!metadata.isFile() || metadata.size > 131072) throw new Error("Begrenzte eigene Textkonstante erforderlich");
  const value: unknown = JSON.parse(readFileSync(target, "utf8"));
  return value;
}

function chunks(value: unknown): string[] {
  if (!Array.isArray(value) || value.length > 140 || value.some((part: unknown) => typeof part !== "string" || [...part].length > 60)) {
    throw new Error("Textkonstante benötigt begrenzte Zeichenketten");
  }
  return value as string[];
}

function textValue(root: string, page: string, position: string): string {
  const directory = `source-texts/page-${page}`;
  const value = ownConstant(root, `${directory}/text-${position}.json`);
  let parts: string[];
  if (value !== null && typeof value === "object" && !Array.isArray(value)) {
    const record = value as Record<string, unknown>;
    if (Object.keys(record).length !== 1 || !Array.isArray(record.parts) || record.parts.length < 1 || record.parts.length > 128) {
      throw new Error("Begrenzte Textteilzuordnung erforderlich");
    }
    parts = record.parts.flatMap((name: unknown) => {
      if (typeof name !== "string" || !/^text-\d+-part-\d+\.json$/.test(name)) throw new Error("Ungültige Textteildatei");
      return chunks(ownConstant(root, `${directory}/${name}`));
    });
  } else parts = chunks(value);
  const text = parts.join("");
  if ([...text].length > 131072) throw new Error("Textkonstante ist zu groß");
  return text;
}

export function expandTextConstants(root: string, html: string): string {
  const marker = /\{\{(text|paragraphs|items):([0-9]{1,3}):([0-9]{1,5})(?::([0-9]{1,5}))?\}\}/g;
  if (["{{text:", "{{paragraphs:", "{{items:"].some((token) => html.replace(marker, "").includes(token))) {
    throw new Error("Ungültige Textkonstantenreferenz");
  }
  let expandedBytes = Buffer.byteLength(html);
  return html.replace(marker, (_match: string, kind: string, page: string, first: string, last: string | undefined) => {
    const start = Number(first);
    const end = last === undefined ? start + 1 : Number(last);
    if ((kind === "text" && last !== undefined) || (kind !== "text" && (last === undefined || end <= start || end > start + 10000))) {
      throw new Error("Ungültiger Textkonstantenbereich");
    }
    const output: string[] = [];
    for (let position = start; position < end; position++) {
      let value = textValue(root, page, String(position))
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#x27;");
      if (kind !== "text") {
        const tag = kind === "paragraphs" ? "p" : "li";
        value = `<${tag}>${value}</${tag}>`;
      }
      expandedBytes += Buffer.byteLength(value);
      if (expandedBytes > 8 * 1024 * 1024) throw new Error("Zusammengesetzte Seite ist zu groß");
      output.push(value);
    }
    return output.join("");
  });
}

export function siteTextConstants(root: string): Plugin {
  return {
    name: "assigned-build-time-text-constants",
    enforce: "pre",
    handleHotUpdate(context) {
      if (context.file.startsWith(resolve(root, "source-texts") + sep)) context.server.ws.send({ type: "full-reload" });
    },
    transformIndexHtml: {
      order: "pre",
      handler: (html) => expandTextConstants(root, html),
    },
  };
}
