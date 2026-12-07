import { lstatSync, readFileSync } from "node:fs";
import { dirname, relative, resolve, sep } from "node:path";
import ts from "typescript";
import type { Plugin } from "vite";

function ownTextFile(root: string, name: string): unknown {
  const path = resolve(root, name);
  const local = relative(root, path).split(sep).join("/");
  if (!/^source-texts\/page-\d+\/text-\d+(?:-part-\d+)?\.json$/.test(local)) throw new Error("Ungültiger Originaltextpfad");
  let current = root;
  for (const part of local.split("/")) {
    current = resolve(current, part);
    if (lstatSync(current).isSymbolicLink()) throw new Error("Originaltext darf keine Verknüpfungen verwenden");
  }
  return JSON.parse(readFileSync(path, "utf8")) as unknown;
}

function textValue(root: string, path: string): string {
  const value = ownTextFile(root, path);
  if (Array.isArray(value) && value.every((part): part is string => typeof part === "string")) return value.join("");
  if (value && typeof value === "object" && "parts" in value && Array.isArray(value.parts)) {
    return value.parts
      .map((part: unknown) => {
        if (typeof part !== "string") throw new Error("Ungültiger Originaltextteil");
        return textValue(root, relative(root, resolve(dirname(resolve(root, path)), part)));
      })
      .join("");
  }
  throw new Error("Ungültige Originaltextdaten");
}

export function originalTextData(root: string): Plugin {
  return {
    name: "own-original-text-data",
    enforce: "pre",
    transform(code, id) {
      const file = id.split("?")[0];
      if (!/\.tsx?$/.test(file) || file.includes("/node_modules/")) return;
      const source = ts.createSourceFile(file, code, ts.ScriptTarget.Latest, true, file.endsWith(".tsx") ? ts.ScriptKind.TSX : ts.ScriptKind.TS);
      const replacements: { start: number; end: number; value: string }[] = [];
      for (const statement of source.statements) {
        if (!ts.isImportDeclaration(statement) || !ts.isStringLiteral(statement.moduleSpecifier)) continue;
        const binding = statement.importClause;
        if (!binding?.name || binding.namedBindings || binding.isTypeOnly) continue;
        const target = resolve(dirname(file), statement.moduleSpecifier.text);
        const local = relative(root, target).split(sep).join("/");
        if (!/^source-texts\/page-\d+\/text-\d+(?:\.ts)?$/.test(local)) continue;
        const json = local.replace(/\.ts$/, "") + ".json";
        this.addWatchFile(resolve(root, json));
        const value = `const ${binding.name.text} = ${JSON.stringify(textValue(root, json))};`;
        replacements.push({ start: statement.getStart(source), end: statement.end, value });
      }
      if (!replacements.length) return;
      let transformed = code;
      for (const item of replacements.reverse()) transformed = transformed.slice(0, item.start) + item.value + transformed.slice(item.end);
      return { code: transformed, map: null };
    },
  };
}
