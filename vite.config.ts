import { resolve } from "node:path";
import { defineConfig } from "vite";

export default defineConfig(({ mode }) => {
  if (!["admin", "freelancer"].includes(mode)) throw new Error("Frontend-Modus erforderlich");
  const proxy = { target: "http://127.0.0.1:5000", xfwd: true };
  return {
    root: resolve("frontends", mode),
    publicDir: resolve("frontends", "public"),
    build: { outDir: resolve("dist", mode), emptyOutDir: true },
    server: { proxy: { "/api": proxy, "^/customer(?:/|$)": proxy } },
  };
});
