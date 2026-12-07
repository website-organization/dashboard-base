import { resolve } from "node:path";
import { defineConfig } from "vite";

export default defineConfig({
  build: {
    outDir: resolve("dist/portal"),
    emptyOutDir: true,
    lib: {
      entry: { portal: resolve("frontends/customer/main.ts"), mobile: resolve("frontends/customer/mobile.ts") },
      formats: ["es"],
      fileName: (_format, name) => `${name}.js`,
      cssFileName: "portal",
    },
  },
});
