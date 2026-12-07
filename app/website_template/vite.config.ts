import { resolve } from "node:path";
import { defineConfig } from "vite";
import { originalTextData } from "./scripts/original-text-data";
import { projectScope } from "./scripts/project-scope";

const root = import.meta.dirname;
const preview = new URL("https://" + (process.env.WEBSITE_PREVIEW_HOST ?? "localhost:5173"));

export default defineConfig({
  root,
  appType: "spa",
  base: process.env.WEBSITE_RELEASE_BASE ?? "/",
  assetsInclude: ["**/*.svgz", "**/*.{zip,doc,xls,ppt,docx,xlsx,pptx,odt,ods,odp,rtf,csv,bin}"],
  plugins: [projectScope(root), originalTextData(root)],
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
    rollupOptions: { input: resolve(root, "index.html") },
  },
});
