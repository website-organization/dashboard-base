import assert from "node:assert/strict";
import type { Browser, BrowserContext, Page } from "playwright";
import type { LeadTask, LeadProof } from "./lead-protocol.js";
import { pageVersion } from "./software-versions.js";

export async function leadContext(browser: Browser, task: LeadTask, admin: boolean): Promise<BrowserContext> {
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, serviceWorkers: "block" });
  context.setDefaultTimeout(15_000);
  context.setDefaultNavigationTimeout(30_000);
  await context.routeWebSocket("**/*", (route) => route.close());
  const writes = new Set([
    "/api/login",
    "/api/logout",
    "/api/leads/decisions",
    "/api/leads/undo",
    ...task.targetIds.map((identifier) => `/api/leads/${identifier}/status`),
  ]);
  await context.route("**/*", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const origin = task.origins[admin ? 0 : 1];
    const allowed = url.origin === origin && !url.username && !url.password;
    const read = ["GET", "HEAD", "OPTIONS"].includes(request.method());
    if (allowed && (read || writes.has(url.pathname))) await route.continue();
    else await route.abort("blockedbyclient");
  });
  return context;
}

export async function leadLogin(context: BrowserContext, task: LeadTask, admin: boolean): Promise<Page> {
  const page = await context.newPage();
  const user = task.users[admin ? 0 : 1];
  await page.goto(task.origins[admin ? 0 : 1]);
  await page.locator("#username").fill(user.username);
  await page.locator("#password").fill(user.password);
  await page.getByRole("button", { name: "Anmelden", exact: true }).click();
  await page.getByRole("button", { name: "Abmelden", exact: true }).waitFor();
  return page;
}

export async function leadImage(page: Page, proof: LeadProof, name: string): Promise<void> {
  await pageVersion(page, proof, name === "lead-admin" ? "admin" : "freelancer");
  await page.evaluate(async () => document.fonts.ready);
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "LEAD_LAYOUT_OVERFLOW");
  const image = await page.screenshot({ type: "jpeg", quality: 75, fullPage: true });
  assert.ok(image.length <= 1_048_576, "LEAD_SCREENSHOT_LIMIT");
  proof.images.push({ name, content: image.toString("base64") });
}
