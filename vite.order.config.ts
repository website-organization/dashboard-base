import { resolve } from "node:path";
import { defineConfig } from "vite";

export default defineConfig({
  build: {
    outDir: resolve("dist/order"),
    emptyOutDir: true,
    lib: { entry: resolve("frontends/customer/order.ts"), name: "CustomerOrder", formats: ["es"], fileName: "order", cssFileName: "order" },
  },
});
