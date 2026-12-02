import { existsSync, realpathSync } from "node:fs";
import { isAbsolute, relative, resolve } from "node:path";
import type { Plugin } from "vite";

export function projectScope(directory: string): Plugin {
  const root = realpathSync(directory);
  return {
    name: "own-website-project",
    enforce: "pre",
    async resolveId(source, importer, options) {
      if (source.startsWith("//") || /^[A-Za-z][A-Za-z0-9+.-]*:/.test(source))
        throw new Error(`Website-Code darf keine externen Codequellen importieren: ${source}`);
      const resolved = await this.resolve(source, importer, { ...options, skipSelf: true });
      if (!resolved || resolved.external || resolved.id.startsWith("\0")) return resolved;
      const path = resolved.id.split("?")[0];
      if (isAbsolute(path) && existsSync(path)) {
        const name = relative(root, realpathSync(path));
        if (name === ".." || name.startsWith("../") || isAbsolute(name))
          throw new Error(`Website-Code darf ausschließlich eigene Module importieren: ${source}`);
      } else if (source.startsWith(".")) {
        const name = relative(root, resolve(importer ? resolve(importer.split("?")[0], "..") : root, source));
        if (name === ".." || name.startsWith("../") || isAbsolute(name)) throw new Error(`Fremdes Website-Modul: ${source}`);
      }
      return resolved;
    },
  };
}
