import { resolve } from "node:path";
import { defineConfig } from "vite";
import { localSessionProxy } from "./local-session-proxy";

export default defineConfig(({ mode }) => {
  if (!["admin", "freelancer"].includes(mode)) throw new Error("Frontend-Modus erforderlich");
  const proxy = localSessionProxy("http://127.0.0.1:5000", mode);
  const release = process.env.DASHBOARD_RELEASE ?? "local";
  if (!(release === "local" || (release.length === 40 && /^[a-f0-9]{40}$/.test(release)))) {
    throw new Error("Gültige Dashboard-Release-Version erforderlich");
  }
  return {
    plugins: [
      {
        name: "dashboard-release",
        transformIndexHtml: () => [{ tag: "meta", attrs: { name: "dashboard-release", content: release }, injectTo: "head" }],
      },
    ],
    root: resolve("frontends", mode),
    publicDir: resolve("frontends", "public"),
    build: { outDir: resolve("dist", mode), emptyOutDir: true },
    server: {
      proxy: {
        "/api/live": localSessionProxy("http://127.0.0.1:5001", mode),
        "/api": proxy,
        "/static": proxy,
        "^/customer(?:/|$)": proxy,
        "^/portal(?:/|$)": proxy,
      },
    },
  };
});
