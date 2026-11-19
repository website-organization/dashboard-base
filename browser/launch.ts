import type { LaunchOptions } from "playwright";

export function browserLaunchOptions(): LaunchOptions {
  return {
    headless: true,
    chromiumSandbox: true,
    env: { ...process.env, LANG: "C.UTF-8", LC_ALL: "C.UTF-8" },
  };
}
