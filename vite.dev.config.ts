import { defineConfig, mergeConfig } from "vite";
import { localSessionProxy } from "./local-session-proxy";
import sharedConfig from "./vite.config";

export default defineConfig((environment) => {
  const proxy = localSessionProxy("http://127.0.0.1:5000", environment.mode);
  return mergeConfig(sharedConfig(environment), {
    server: {
      proxy: {
        "/api/live": localSessionProxy("http://127.0.0.1:5001", environment.mode),
        "/api": proxy,
        "/static": proxy,
        "^/customer(?:/|$)": proxy,
        "^/portal(?:/|$)": proxy,
      },
    },
  });
});
