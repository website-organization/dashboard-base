import type { LaunchOptions } from "playwright";

export function browserLaunchOptions(localCertificates = false): LaunchOptions {
  return {
    headless: true,
    ...(localCertificates ? { args: ["--ignore-certificate-errors"] } : {}),
    chromiumSandbox: true,
    env: { ...process.env, LANG: "C.UTF-8", LC_ALL: "C.UTF-8" },
  };
}
