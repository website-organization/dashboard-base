import type { Browser, BrowserContext, Page } from "playwright";
import type { BrowserTask, BrowserProof } from "./protocol.js";
import { checkReadableLayout } from "./layout.js";
import { pageVersion } from "./software-versions.js";

export const portal = "https://kunden.bievjucs-websites.de";

export async function taskContext(browser: Browser, task: BrowserTask, mobile: boolean): Promise<BrowserContext> {
  const hosts = new Set([new URL(portal).hostname, `vorschau.${task.slug}.bievjucs-websites.de`, `live-${task.slug}.bievjucs-websites.de`]);
  const context = await browser.newContext({
    viewport: mobile ? { width: 320, height: 844 } : { width: 1440, height: 1000 },
    isMobile: mobile,
    hasTouch: mobile,
    deviceScaleFactor: 1,
    serviceWorkers: "block",
    acceptDownloads: false,
  });
  await context.route("**/*", async (route) => {
    const url = new URL(route.request().url());
    if (url.protocol === "https:" && hosts.has(url.hostname) && (!url.port || url.port === "443") && !url.username && !url.password) {
      await route.continue();
    } else await route.abort("blockedbyclient");
  });
  context.setDefaultTimeout(15_000);
  await context.routeWebSocket("**/*", (route) => route.close());
  context.setDefaultNavigationTimeout(30_000);
  return context;
}

export async function login(page: Page, task: BrowserTask): Promise<void> {
  await page.goto(portal + "/portal/login");
  await page.locator('[name="customer_code"]').fill(task.customerCode);
  await page.getByRole("button", { name: "Meinen Bereich öffnen ↗", exact: true }).click();
  await page.waitForURL(portal + "/portal");
}

export async function screenshot(page: Page, proof: BrowserProof, name: string): Promise<void> {
  if (new URL(page.url()).origin === portal) await pageVersion(page, proof, "portal");
  await page.evaluate(async () => {
    await document.fonts.ready;
  });
  const fits = await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);
  if (!fits) throw new Error("LAYOUT_OVERFLOW");
  const content = await page.screenshot({ type: "jpeg", quality: 75, fullPage: true });
  if (content.byteLength > 1_048_576) throw new Error("SCREENSHOT_LIMIT");
  proof.images.push({ name, content: content.toString("base64") });
  await checkReadableLayout(page);
}

export async function checkedPage(context: BrowserContext, errors: string[]): Promise<Page> {
  context.on("page", (page) => {
    page.on("pageerror", () => errors.push("PAGE_SCRIPT_ERROR"));
    page.on("console", (message) => {
      if (message.type() === "error") errors.push("CONSOLE_ERROR");
    });
    page.on("response", (response) => {
      if (response.status() >= 400) errors.push("RESOURCE_FAILED");
    });
  });
  return context.newPage();
}
