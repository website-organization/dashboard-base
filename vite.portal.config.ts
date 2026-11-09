import { resolve } from "node:path";
import { defineConfig } from "vite";

export default defineConfig({
  build: {
    outDir: resolve("dist/portal"),
    emptyOutDir: true,
    lib: { entry: resolve("frontends/customer/main.ts"), name: "CustomerPortal", formats: ["es"], fileName: "portal", cssFileName: "portal" },
  },
});
