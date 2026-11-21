import { functionContext } from "./function-context.js";
import type { Page, Response } from "playwright";
import type { SourceFunctionTask } from "./function-task.js";

async function entryAddress(page: Page, task: SourceFunctionTask, alias: URL): Promise<URL> {
  if (alias.origin !== task.origin || alias.username || alias.password) throw new Error("FUNCTION_ALIAS_OUTSIDE_SCOPE");
  if (alias.pathname.endsWith("/") || alias.pathname.endsWith(".html")) return alias;
  const response = await page.request.get(alias.href, { headers: { authorization: task.authorization }, maxRedirects: 0 });
  try {
    if (response.status() === 200) return alias;
    const location = response.headers().location;
    if (!location || ![301, 302, 307, 308].includes(response.status())) throw new Error("FUNCTION_ALIAS_UNAVAILABLE");
    const normalized = new URL(alias);
    normalized.pathname += "/";
    const target = new URL(location, alias);
    if (!target.hash) target.hash = alias.hash;
    if (target.href !== normalized.href) throw new Error("FUNCTION_ALIAS_REDIRECT_CHANGED");
    return normalized;
  } finally {
    await response.dispose();
  }
}

async function clickFallback(page: Page, entry: URL, canonical: URL): Promise<void> {
  const response = await page.goto(entry.href);
  if (response?.status() !== 200 || page.url() !== entry.href) throw new Error("FUNCTION_ALIAS_FALLBACK_UNAVAILABLE");
  for (const link of await page.getByRole("link", { name: /\S/u }).all()) {
    const href = await link.getAttribute("href");
    if (!href || new URL(href, entry).href !== canonical.href || !(await link.isVisible())) continue;
    const [result] = await Promise.all([
      page.waitForResponse((value) => value.url() === canonical.href && value.request().isNavigationRequest()),
      link.click(),
    ]);
    if (result.status() === 200 && page.url() === canonical.href) return;
  }
  throw new Error("FUNCTION_ALIAS_FALLBACK_FAILED");
}

export async function checkStaticAliases(page: Page, task: SourceFunctionTask, path: string, aliases: string[]): Promise<void> {
  const browser = page.context().browser();
  const viewport = page.viewportSize();
  if (!browser || !viewport) throw new Error("FUNCTION_ALIAS_CONTEXT_UNAVAILABLE");
  const fallback = await functionContext(browser, task, viewport.width, [], new Map(), { javaScriptEnabled: false });
  try {
    const plain = await fallback.newPage();
    for (const original of aliases) {
      const alias = new URL(original, task.origin);
      alias.search = "?source-alias-check=1";
      alias.hash = "source-alias-check";
      const entry = await entryAddress(page, task, alias);
      const canonical = new URL(path, task.origin + "/");
      await clickFallback(plain, entry, canonical);
      canonical.search = alias.search;
      canonical.hash = alias.hash;
      await followAlias(page, entry, canonical);
    }
  } finally {
    await fallback.close();
  }
}

async function followAlias(page: Page, entry: URL, destination: URL): Promise<void> {
  const resource = new URL(destination);
  resource.hash = "";
  let status: number | undefined;
  const received = (response: Response): void => {
    const request = response.request();
    if (request.isNavigationRequest() && request.frame() === page.mainFrame() && response.url() === resource.href) status = response.status();
  };
  page.on("response", received);
  try {
    await page.goto(entry.href, { waitUntil: "commit" });
    await page.waitForURL(destination.href, { waitUntil: "domcontentloaded" });
    if (status !== 200) throw new Error("FUNCTION_ALIAS_DESTINATION_FAILED");
  } catch {
    throw new Error("FUNCTION_ALIAS_DESTINATION_FAILED");
  } finally {
    page.off("response", received);
  }
}
