import { readdirSync } from "node:fs";
import { relative, resolve } from "node:path";
import { defineConfig } from "vite";
import { siteTextConstants } from "./scripts/text-constants";
import { projectScope } from "./scripts/project-scope";

const root = import.meta.dirname;
const preview = new URL("https://" + (process.env.WEBSITE_PREVIEW_HOST ?? "localhost:5173"));

function htmlEntries(directory: string): string[] {
  return readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    if (entry.isSymbolicLink()) throw new Error("Website-Projekt darf keine verknüpften Quellen enthalten");
    if (["node_modules", "dist", ".git"].includes(entry.name)) return [];
    const path = resolve(directory, entry.name);
    return entry.isDirectory() ? htmlEntries(path) : entry.name.endsWith(".html") ? [path] : [];
  });
}

export default defineConfig({
  root,
  base: process.env.WEBSITE_RELEASE_BASE ?? "/",
  assetsInclude: ["**/*.svgz", "**/*.{zip,doc,xls,ppt,docx,xlsx,pptx,odt,ods,odp,rtf,csv,bin}"],
  plugins: [projectScope(root), siteTextConstants(root)],
  worker: { plugins: () => [projectScope(root)] },
  server: {
    host: "127.0.0.1",
    strictPort: true,
    allowedHosts: [preview.hostname],
    fs: { strict: true, allow: [root] },
    hmr: { protocol: "wss", host: preview.hostname, clientPort: Number(preview.port || "443"), path: "/__vite_hmr" },
  },
  build: {
    outDir: resolve(root, "dist"),
    assetsInlineLimit: 0,
    rollupOptions: { input: Object.fromEntries(htmlEntries(root).map((path) => [relative(root, path).replace(/\.html$/, ""), path])) },
  },
});
