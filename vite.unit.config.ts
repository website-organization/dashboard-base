import { defineConfig } from "vite";
import { resolve } from "node:path";

export default defineConfig({
  build: {
    target: "node22",
    outDir: "dist/units",
    emptyOutDir: true,
    minify: false,
    sourcemap: true,
    lib: { entry: resolve("unit/frontend.ts"), formats: ["es"], fileName: () => "frontend-units.mjs" },
    rollupOptions: {
      external: [/^node:/],
      treeshake: false,
    },
  },
});
