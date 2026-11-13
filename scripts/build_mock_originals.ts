import { readdirSync } from "node:fs";
import { resolve } from "node:path";
import { build, createLogger } from "vite";

for (const slug of ["target-mock-site-01-original", "target-mock-site-02-original", "target-mock-site-03-original"]) {
  const root = resolve("fixtures/mock-websites/all_websites", slug);
  const logger = createLogger();
  const entries = readdirSync(root, { withFileTypes: true })
    .filter((entry) => entry.isFile() && entry.name.endsWith(".html"))
    .map((entry) => resolve(root, entry.name));
  await build({
    root,
    configFile: false,
    base: "/",
    customLogger: logger,
    css: { postcss: { plugins: [] } },
    build: { outDir: resolve("dist/mock-originals", slug), emptyOutDir: true, rollupOptions: { input: entries } },
  });
  if (logger.hasWarned) throw new Error("Original-Mockwebsite enthält Build-Warnungen: " + slug);
}
