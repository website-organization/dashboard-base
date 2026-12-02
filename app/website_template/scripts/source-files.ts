import { readdirSync } from "node:fs";
import { resolve, relative } from "node:path";

const ignored = new Set(["node_modules", "dist", ".git", ".vite"]);
const configuration = new Set(["package.json", "package-lock.json", "vite.config.ts", "tsconfig.json", "eslint.config.ts"]);

export function sourceFiles(directory = process.cwd()): string[] {
  return readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    if (ignored.has(entry.name)) return [];
    const path = resolve(directory, entry.name);
    if (entry.isSymbolicLink()) throw new Error(`Verknüpfte Website-Datei: ${path}`);
    const name = relative(process.cwd(), path);
    if (configuration.has(name) || name.startsWith("scripts/") || entry.name.startsWith(".")) return [];
    return entry.isDirectory() ? sourceFiles(path) : [path];
  });
}
